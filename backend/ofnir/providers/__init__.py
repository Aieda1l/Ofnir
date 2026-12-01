"""Provider adapter layer isolating all external $0 financial APIs."""

from ofnir.providers.finnhub import FinnhubNewsProvider
from ofnir.providers.fixtures import (
    FixtureFilingsProvider,
    FixtureFundamentalsProvider,
    FixtureMacroProvider,
    FixtureNewsProvider,
    FixturePriceProvider,
)
from ofnir.providers.fred import DEFAULT_MACRO_SERIES, FredMacroProvider
from ofnir.providers.protocols import (
    FilingsFetchResult,
    FilingsProvider,
    FundamentalsFetchResult,
    FundamentalsProvider,
    IngestionBundle,
    MacroFetchResult,
    MacroProvider,
    NewsFetchResult,
    NewsItem,
    NewsProvider,
    PriceProvider,
    PricesFetchResult,
    ProviderFreshness,
    QuoteFetchResult,
    QuoteSnapshot,
)
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.providers.sec_edgar import SecEdgarProvider
from ofnir.providers.service import DataIngestionService
from ofnir.providers.tiingo import TiingoPriceProvider

__all__ = [
    "DEFAULT_MACRO_SERIES",
    "DataIngestionService",
    "FilingsFetchResult",
    "FilingsProvider",
    "FinnhubNewsProvider",
    "FixtureFilingsProvider",
    "FixtureFundamentalsProvider",
    "FixtureMacroProvider",
    "FixtureNewsProvider",
    "FixturePriceProvider",
    "FredMacroProvider",
    "FundamentalsFetchResult",
    "FundamentalsProvider",
    "IngestionBundle",
    "MacroFetchResult",
    "MacroProvider",
    "NewsFetchResult",
    "NewsItem",
    "NewsProvider",
    "PriceProvider",
    "PricesFetchResult",
    "ProviderFreshness",
    "QuoteFetchResult",
    "QuoteSnapshot",
    "SecEdgarProvider",
    "TiingoPriceProvider",
    "TokenBucketRateLimiter",
]
