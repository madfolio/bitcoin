# Data source catalogue

Status: desk research, not an executed ingestion audit. Source documentation checked; exact series coverage, API access, historical vintage completeness and redistribution permission must be verified by the collector. No data or credentials are included.

## Tier 1 — initial data pipeline

Target 2015-01-01 onward for main analysis; collect earlier reliable BTC data for cycle research.

| ID | Provider / series | Native frequency | Initial feature |
| --- | --- | --- | --- |
| btc_usd | Coin Metrics BTC CSV: PriceUSD (check ReferenceRateUSD and methodology before selecting a consistent reference) | Daily | Forward target; trailing log returns |
| mvrv | Coin Metrics: CapMVRVCur | Daily | Log ratio, historical percentile |
| btc_supply | Coin Metrics: SplyCur | Daily | Supply growth |
| issuance | Coin Metrics: IssTotNtv or documented issuance measure | Daily | Trailing issuance / supply |
| hash_rate | Coin Metrics: HashRate (verify availability) | Daily | 30/90-day change |
| us_m2 | FRED M2SL | Monthly | 3-month and 12-month growth |
| fed_assets | FRED WALCL | Weekly Wednesday | 4/13-week growth |
| treasury_account | FRED WDTGAL | Weekly Wednesday | Liquidity proxy input |
| reverse_repo | FRED RRPONTSYD | Business day | Liquidity proxy input |
| usd | FRED DTWEXBGS | Business day | 7/30-day changes |
| real_yields | FRED DFII10 | Business day | Level and percentage-point change |
| nasdaq | FRED NASDAQ100 | Business day | 7/30/90-day returns |
| vix | FRED VIXCLS | Business day | Level and change |
| halving | Bitcoin block heights | Block-based | Cycle fraction, subsidy, blocks to next halving |
| stablecoins | DefiLlama aggregate stablecoin supply | Daily | 30/90-day growth; distinguish circulating USD-pegged supply from price-driven market cap |

Coin Metrics archive: https://github.com/coinmetrics/data/blob/master/csv/btc.csv ; candidate download https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv . Community data is CC BY-NC 4.0; include attribution, verify terms before publication or commercial use. https://github.com/coinmetrics/data/blob/master/LICENSE

FRED API: https://fred.stlouisfed.org/docs/api/fred/series_observations.html ; ALFRED realtime periods: https://fred.stlouisfed.org/docs/api/fred/realtime_period.html . A free FRED API key is required for API requests; store as FRED_API_KEY in environment/GitHub Secrets. Review series-specific rights: https://fred.stlouisfed.org/docs/api/terms_of_use.html . Current-revision CSVs are suitable for exploration but not sufficient for a historical release-aware backtest.

Fed liquidity proxy in USD billions: WALCL / 1000 - WDTGAL / 1000 - RRPONTSYD, aligned to a common Wednesday observation where available, after all components have been released. This is a heuristic, not an official liquidity measure. Do not mix weekly averages with Wednesday balances or assume daily balance sheet observations.

DefiLlama: https://api-docs.defillama.com/ ; candidate endpoint https://stablecoins.llama.fi/stablecoincharts/all . Inspect payload and terms before implementation.

## Tier 2 — global and positioning extensions

| Indicator | Candidate source | Main issue |
| --- | --- | --- |
| Broad money composite | IMF MFS Monetary Aggregates https://data.imf.org/en/datasets/MFS_MA and national central banks | Harmonised definitions, country coverage, FX and release/vintage history |
| Central bank assets | BIS https://data.bis.org/topics/CBTA | Compare distinct balance sheet measures; publication delay |
| Global foreign-currency credit | BIS https://data.bis.org/topics/GLI | Quarterly credit, NOT global M2 |
| Perpetual funding | Binance derivatives API and public archives https://github.com/binance/binance-public-data | Venue-specific, settlement timing, changing contract coverage |
| Dated futures carry | Historical spot and dated futures contract prices | Contract expiry, annualisation, roll and matched timestamps; funding is not equivalent |
| ETF flows | https://farside.co.uk/btc/ | Short history from US spot ETF era, timing, reuse permission |
| Sentiment | https://alternative.me/crypto/fear-and-greed-index/ | Short history and methodology revisions |
| Liquidation maps | Historical provider snapshots or forward collection | Actual historical liquidation events do not reconstruct the pre-event map; venue coverage |

Futures carry research motivation: BIS Working Paper 1087, https://www.bis.org/publications/working-paper-1087-crypto-carry . Treat findings as hypotheses to reproduce, not assigned model weights.

Global broad money: initially choose US, euro area, China and Japan as a documented partial composite. Retain original currency, original units, definition, publication time and vintage. Compare fixed-weight local-currency growth with USD-converted growth; label as a four-economy proxy, not total world M2. Avoid double-counting euro area members.

## Storage and timestamps

Raw source snapshots and normalized Parquet remain outside public docs unless explicitly approved for redistribution. Normalized long-form schema: series_id, observation_at, available_at, retrieved_at, vintage_id, value, unit, frequency, source, quality_flag. Preserve raw payload checksums and provider metadata. A release date without verified time should conservatively become usable the following UTC day; revised series require actual vintages or exclusion from predictive tests. For crypto historical archives, distinguish verified original publication from retrospectively reconstructed series; document assumptions and test sensitivity to availability delays. Never use incomplete daily bars. Join observations backward by availability at the forecast cutoff and choose the newest applicable observation/vintage; apply freshness limits. Keep actual observation and release timestamps separate.

## First acceptance test

1. Download Coin Metrics BTC and core FRED series; validate fields, numeric units, duplicate timestamps and missing observations.
2. Generate per-series coverage (first/last non-null observations, count, gaps, revisions, available-time quality, license status) with data hashes.
3. Demonstrate that a monthly M2 value is not visible before release and that a subsequent revision cannot affect an earlier forecast origin.
4. Derive supply and halving features without using future block timestamps.
5. Export only permitted summary/coverage information to public Pages. Do not publish signals or forecasts until methodology acceptance criteria are met.

Use separate matched datasets by source availability instead of discarding all pre-ETF history. No API keys, model results, automated jobs or deployment changes are part of this documentation commit.
