import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const SCREENSHOT_DIR = path.resolve(process.cwd(), 'e2e-screenshots');
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

async function assertNoHorizontalOverflow(page: Page, label: string) {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `Horizontal overflow detected in ${label}: scrollWidth=${metrics.scrollWidth} > clientWidth=${metrics.clientWidth}`,
  ).toBeLessThanOrEqual(metrics.clientWidth + 1);
}

async function assertNoSeriousAxeViolations(page: Page, label: string) {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
    .analyze();
  const seriousOrCritical = results.violations.filter(
    (v) => v.impact === 'critical' || v.impact === 'serious',
  );
  expect(
    seriousOrCritical,
    `Axe violations in ${label}: ${JSON.stringify(seriousOrCritical.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 2).map((n) => n.target) })), null, 2)}`,
  ).toEqual([]);
}

test.describe('Ofnir Workstation E2E, Responsive & Accessibility Verification', () => {
  test('full vertical slice: discovery, SSE dossier, Reverse-DCF, evidence drawer, thesis, VETO, portfolio, validation', async ({ page }) => {
    const consoleErrors: string[] = [];
    const failedRequests: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => consoleErrors.push(err.message));
    page.on('response', (res) => {
      if (res.status() >= 400 && !res.url().includes('favicon')) {
        failedRequests.push(`${res.status()} ${res.url()}`);
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');

    // 1. Discovery Screener loads with ACME & VETO
    await expect(page.getByTestId('discovery-view')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText('ACME').first()).toBeVisible();
    await expect(page.getByText('VETO').first()).toBeVisible();
    await assertNoHorizontalOverflow(page, 'desktop-light-discovery');
    await assertNoSeriousAxeViolations(page, 'desktop-light-discovery');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '01-desktop-light-discovery.png'), fullPage: false });

    // 2. Open ACME via Discovery Research button -> SSE stream -> Dossier
    const acmeRow = page.locator('tr', { hasText: 'ACME' }).first();
    await acmeRow.getByRole('button', { name: /Research/i }).click();
    await expect(page.getByTestId('dossier-view')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId('risk-gate-banner')).toHaveAttribute('data-risk-status', 'CLEAR');
    await expect(page.getByTestId('kpi-strip')).toBeVisible();
    await assertNoHorizontalOverflow(page, 'desktop-light-dossier-acme');
    await assertNoSeriousAxeViolations(page, 'desktop-light-dossier-acme');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '02-desktop-light-dossier-acme.png'), fullPage: false });

    // 3. Valuation & Quant tab + instant Reverse-DCF recalculation
    await page.getByRole('tab', { name: /Valuation & Quant/i }).click();
    await expect(page.getByText('Interactive Reverse-DCF Controls')).toBeVisible();
    const sbcSwitch = page.getByRole('switch', { name: /Deduct stock-based compensation/i });
    await sbcSwitch.click();
    await expect(page.getByText(/\(\d+\.\d ms\)/)).toBeVisible({ timeout: 10_000 });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '03-desktop-light-valuation.png'), fullPage: false });

    // 4. Bull vs. Bear tab + Evidence Drawer
    await page.getByRole('tab', { name: /Bull vs\. Bear & Forensics/i }).click();
    await expect(page.getByText('Independent Bull Case')).toBeVisible();
    await expect(page.getByText('Independent Bear Case')).toBeVisible();
    const evidenceBtn = page.getByRole('button', { name: /10-K|Filing Source|Item/i }).first();
    await evidenceBtn.click();
    await expect(page.getByTestId('evidence-drawer')).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText('Source Provenance Inspector')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '04-desktop-light-evidence-drawer.png'), fullPage: false });
    await page.getByRole('button', { name: /Close evidence drawer/i }).click();
    await expect(page.getByTestId('evidence-drawer')).toBeHidden();

    // 5. Save Thesis Checkpoint
    await page.getByRole('button', { name: /Save Thesis/i }).click();
    await expect(page.getByTestId('thesis-dialog')).toBeVisible();
    await page.getByLabel(/Core Conviction/i).fill('High-ROIC compounder trading below conservative base value.');
    await page.getByRole('button', { name: /Commit Checkpoint/i }).click();
    await expect(page.getByTestId('thesis-dialog')).toBeHidden({ timeout: 10_000 });
    await page.getByRole('tab', { name: /Thesis & Audit Log/i }).click();
    await expect(page.getByText(/High-ROIC compounder trading below/i)).toBeVisible();

    // 6. Command Palette (Ctrl+K) -> Analyze VETO -> Verify dominant VETO banner
    await page.keyboard.press('Control+k');
    const cmdInput = page.getByPlaceholder(/Type a ticker/i);
    await expect(cmdInput).toBeVisible();
    await cmdInput.fill('VETO');
    await page.getByText(/Run Full Analysis Pipeline for/i).click();
    await expect(page.getByTestId('risk-gate-banner')).toHaveAttribute('data-risk-status', 'VETO', { timeout: 30_000 });
    await expect(page.getByText(/NON-OVERRIDABLE/i)).toBeVisible();
    await assertNoSeriousAxeViolations(page, 'desktop-light-dossier-veto');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '05-desktop-light-dossier-veto.png'), fullPage: false });

    // 7. Portfolio Intelligence: add holding, verify metrics, remove holding
    await page.getByRole('button', { name: /Portfolio Risk/i }).click();
    await expect(page.getByTestId('portfolio-view')).toBeVisible({ timeout: 20_000 });
    await page.getByRole('button', { name: /Save Position/i }).click();
    await expect(page.getByRole('button', { name: /Remove ACME/i })).toBeVisible({ timeout: 15_000 });
    await assertNoSeriousAxeViolations(page, 'desktop-light-portfolio');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '06-desktop-light-portfolio.png'), fullPage: false });
    await page.getByRole('button', { name: /Remove ACME/i }).click();

    // 8. Validation Laboratory: run 6-strategy walk-forward
    await page.getByRole('button', { name: /Validation Lab/i }).click();
    await expect(page.getByTestId('validation-view')).toBeVisible();
    await page.getByRole('button', { name: /Run 6-Strategy Walk-Forward/i }).click();
    await expect(page.getByText('Strategy Leaderboard')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText('Mandatory Methodological & Bias Disclosures')).toBeVisible();
    await assertNoSeriousAxeViolations(page, 'desktop-light-validation');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '07-desktop-light-validation.png'), fullPage: false });

    // 9. Dark mode + Responsive Viewports (Desktop 1440, Tablet 768, Mobile 390)
    await page.getByRole('button', { name: /Equity Dossier/i }).click();
    await expect(page.getByTestId('dossier-view')).toBeVisible();
    await page.getByRole('button', { name: /Switch to dark mode/i }).first().click();
    await expect(page.locator('html')).toHaveClass(/dark/);
    await page.waitForTimeout(300);
    await assertNoHorizontalOverflow(page, 'desktop-dark-veto');
    await assertNoSeriousAxeViolations(page, 'desktop-dark-veto');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '08-desktop-dark-veto.png'), fullPage: false });

    await page.setViewportSize({ width: 768, height: 1024 });
    await assertNoHorizontalOverflow(page, 'tablet-dark-veto');
    await assertNoSeriousAxeViolations(page, 'tablet-dark-veto');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '09-tablet-dark-veto.png'), fullPage: false });

    await page.setViewportSize({ width: 390, height: 844 });
    await assertNoHorizontalOverflow(page, 'mobile-dark-veto');
    await assertNoSeriousAxeViolations(page, 'mobile-dark-veto');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '10-mobile-dark-veto.png'), fullPage: false });

    // Switch back to light mode on mobile & check Discovery view
    await page.getByRole('button', { name: /Switch to light mode/i }).first().click();
    await page.getByRole('navigation', { name: /Mobile workspace navigation/i }).getByRole('button', { name: /Discover/i }).click();
    await expect(page.getByTestId('discovery-view')).toBeVisible();
    await page.waitForTimeout(300);
    await assertNoHorizontalOverflow(page, 'mobile-light-discovery');
    await assertNoSeriousAxeViolations(page, 'mobile-light-discovery');
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, '11-mobile-light-discovery.png'), fullPage: false });

    expect(consoleErrors, `Uncaught console errors: ${consoleErrors.join(' | ')}`).toEqual([]);
    expect(failedRequests, `Unexpected failed HTTP requests: ${failedRequests.join(' | ')}`).toEqual([]);
  });
});