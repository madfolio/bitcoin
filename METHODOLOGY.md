# Research methodology

## 1. Research question and preregistration

Do observable indicators improve out-of-sample BTC/USD forecasts relative to simple benchmarks? Define candidate features, transformations, lags, horizons, metrics and evaluation windows before looking at holdout results. Maintain an experiment ledger including failed experiments, data versions, code commit, hyperparameters and results. Associations are not necessarily causal.

## 2. Data and provenance

Target history from 2015 onward; use earlier reliable BTC and network data for halving studies where possible. Shorter histories are acceptable and must be reported. Candidate sources (availability, coverage and licensing to be verified during implementation):

| Source | Candidates |
| --- | --- |
| [Coin Metrics community data](https://github.com/coinmetrics/data) | BTC reference price, issuance and available on-chain metrics |
| [FRED](https://fred.stlouisfed.org/) and [ALFRED](https://alfred.stlouisfed.org/) | M2SL, WALCL, DTWEXBGS, DFII10, NASDAQ100, VIXCLS; historical economic vintages |
| National central banks | Broad money and balance sheets; consistent currencies, definitions and release times |
| [DefiLlama](https://defillama.com/stablecoins) | Stablecoin supply |
| [Farside](https://farside.co.uk/btc/) | US spot BTC ETF flows, subject to access and reuse terms |
| [Alternative.me](https://alternative.me/crypto/fear-and-greed-index/) | Sentiment |
| Exchange/derivatives APIs | Futures basis, funding, open interest and liquidation data |
| Bitcoin block data | Block height, subsidy, difficulty, hash rate and halving events |

Each observation records source, series identifier, observation time, first available time, retrieval time, revision/vintage, units and quality flags. Use UTC and a consistent daily forecast cutoff. Only data actually available by the cutoff may enter a forecast. Never fill a missing history with invented numbers or silently use revised macro data as if originally available. Carry forward released slow-frequency indicators only with age metadata; do not interpolate unpublished values. Use explicit calendar alignment for 24/7 BTC and business-day markets. Keep data local or in authorised storage where redistribution is restricted.

Construct global M2 with documented country coverage, definition and currency conversion methodology; test local-currency growth and USD-converted versions separately to identify exchange-rate effects. Define any Fed net liquidity proxy explicitly, including Treasury General Account and reverse repo series, and do not equate it mechanically with available investment capital. Normalize ETF flows by lagged assets or market cap where appropriate. Distinguish stablecoin issuance from actual BTC purchasing.

## 3. Targets and features

For horizon h in {7,30,90,180,365,730} calendar days, target log(P[t+h]/P[t]) using consistent USD reference prices. Predictions are issued as of t and evaluated only when the target matures. Compute quantiles in log-return space and convert them back to price using the as-of price. Include a directional probability when calibrated.

Use trailing changes, growth rates, standardized surprises, spreads, and theoretically justified valuation ratios rather than blindly correlating trending price levels. Fit scaling, imputation, feature selection and thresholds on training data only. Document availability lags and distinguish contemporaneous relationships from predictive ones. Start with 1, 7, 30, 90 and 180-day lookbacks where appropriate; slow macro series should use native monthly or weekly growth.

## 4. Correlations and lead-lag

Calculate Pearson and Spearman associations between point-in-time features and future BTC returns, using predeclared lags (0, 7, 14, 30, 60, 90, 180 days where applicable). A positive lead means the feature is observed earlier than the forecast origin; do not confuse lead with forecast horizon. Also report contemporaneous return correlations as a separate descriptive output.

For each estimate show sample dates, number of observations, effective sample size, confidence interval and missingness. Use non-overlapping samples as a robustness check and block bootstrap or HAC uncertainty for serial dependence and overlapping returns. Control false discovery across tested feature/lag/horizon combinations. Test sign stability over rolling windows and fixed market periods; compare indicators on matched samples to avoid coverage bias. Treat in-sample peak correlations as exploratory.

## 5. Halving and supply cycle

Halving subsidy changes occur every 210,000 blocks. Historical event heights: 210000, 420000, 630000, 840000; next scheduled height 1050000. Derive exact dates and subsidies from verifiable block data. Estimate future timing using information available at each historical forecast origin, never the realised future halving date. Compute blocks since/until halving, cycle fraction, issuance, annualised supply inflation, difficulty and miner economics where supported. Consider smooth cyclical features, event windows and interactions with liquidity; do not hard-code bull or bear phases or assume stock-to-flow determines price.

Only a few halving events exist. Use leave-one-cycle-out analysis as a descriptive sensitivity check and forward-only cycle holdouts for honest forecasting evaluation. Report limited independent cycles, long-horizon uncertainty, and confounding macro changes. Prefer a simpler model or withhold a forecast when evidence is inadequate.

## 6. Forecast models and validation

Benchmarks: unchanged spot price (zero log return), expanding historical mean return, and trailing momentum. Candidate models: macro/liquidity only; supply/halving only; combined; all eligible groups; regularised linear regression first, nonlinear models only after demonstrating incremental value.

Use expanding-window walk-forward validation. At each origin, training labels must have fully matured before that origin. Purge overlapping labels at train/validation/test boundaries; tune using chronological inner splits with the same rule. Reserve a final untouched evaluation period; freeze choices before opening it. Never use random train/test splits. Compare models on identical test dates, against the strongest relevant baseline, with uncertainty on performance differences. Long horizons require many years of data and may not support meaningful independent validation.

Report MAE and RMSE in returns and USD, out-of-sample R² relative to a named baseline, directional accuracy, Brier score for direction, quantile loss, interval coverage and width. Report performance by horizon, regime and sample size. Estimate predictive distributions using training/calibration residuals or quantile models with chronological calibration; test 50% and 90% interval coverage. Do not imply calibrated probabilities where evidence is insufficient.

## 7. Dashboard semantics

Keep the historical correlation matrix separate from the current signal heatmap. Correlation cells report signed coefficients, sample and uncertainty. Current signal cells report model-derived contributions to expected log return relative to a documented baseline, not manually assigned weights. For linear models use feature contributions relative to training reference; group correlated features and disclose attribution limitations. Nonlinear attribution is explanatory, not causal. Use consistent diverging scales, legends, accessible labels and grey/unavailable cells for stale or unsupported values.

Forecast panel: timestamp, price source, horizon, median, 50% and 90% predictive intervals, calibrated probability of positive return where available, benchmark and historical skill. Fan chart is a set of marginal horizon distributions, not a guaranteed price path. If no candidate beats the baseline or data quality is poor, show baseline or unavailable and explain why.

## 8. Operations and reproducibility

Store immutable forecast records keyed by issue time, horizon, model version and data snapshot identifier. Retain previous predictions even after model updates; score only mature outcomes. Save source metadata, config, random seeds, dependency versions, validation outputs and run logs. Data update failures must surface as stale indicators rather than silently rerunning against invalid data. Keep API secrets out of Git, respect terms and quotas, and publish only permitted aggregates. No automated trading or wallet integration.
