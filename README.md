# Bitcoin Intelligence

A reproducible, research-first Bitcoin market intelligence platform. The objective is to discover whether macroeconomic, crypto-native and structural supply indicators improve forecasts of future BTC/USD returns beyond simple historical benchmarks.

**Status:** Phase 0 — specification only. No live data, trained model, published forecast or deployed dashboard yet.

## Desired outputs

- An indicator heatmap with signed, model-derived contributions to forecasts at 7, 30, 90, 180, 365 and 730 calendar days. Show historical lead-lag correlations separately from current directional signals; display missing, stale or unvalidated signals as unavailable.
- BTC/USD median price forecasts, 50% and 90% prediction intervals, probability of a positive return, and a comparison with baseline forecasts. Do not present illustrative values as predictions.
- Historical forecast-versus-actual charts, out-of-sample error, directional accuracy, interval coverage and benchmark skill by horizon.
- A halving and supply-cycle view showing actual block-height milestones, current subsidy, issuance and estimated next halving date with uncertainty.
- Daily updates, timestamped data provenance and immutable archived forecast records.

## Research scope

| Group | Candidate variables |
| --- | --- |
| Global liquidity | Global M2 growth, US M2, central bank balance sheets, Fed net liquidity proxy |
| Macro and cross-asset | Broad USD index, US real yields, Nasdaq 100, VIX, gold, policy rates |
| Capital flows | Stablecoin supply, spot ETF flows and holdings |
| Supply and halving | Blocks since/until halving, issuance, supply inflation, miner economics, hash rate, difficulty |
| On-chain valuation | MVRV, realised price/capitalisation, long-term holder and illiquid supply |
| Derivatives | Futures basis/carry, funding, open interest, liquidation exposure |
| Sentiment and momentum | Fear & Greed, realised volatility, BTC momentum, seasonality |

These are hypotheses, not validated signals or predetermined weights. Prefer free, reproducible data sources; investigate licensed data only if needed.

## Proposed architecture

Python research and batch-processing engine; pandas, NumPy, SciPy, statsmodels and scikit-learn; Parquet for compact historical data; Streamlit and Plotly for the dashboard. GitHub Actions performs scheduled updates, with Streamlit Community Cloud as the initial hosting candidate, subject to plan limits. The dashboard reads published results rather than retraining models per session.

See [methodology](METHODOLOGY.md), [roadmap](ROADMAP.md) and [development instructions](AGENTS.md).

## Intended use

Research and education only; no wallet connection, trading execution, leverage or personalised financial recommendations. Predictions are uncertain and may not beat simple benchmarks. Do not publish secrets or redistribute data without permission. The repository is currently public; deployment and access decisions remain separate.

## Getting started

Implementation has not begun. The next phase is building and testing data collection adapters and a point-in-time dataset. Installation and run commands will be added once working code exists.
