# Agent instructions

## Project mission

Build Bitcoin Intelligence as a research-first BTC/USD forecasting platform, not a trading bot. Read README.md, METHODOLOGY.md and ROADMAP.md before changing code. The methodology is normative; if a change conflicts with it, explain the issue and propose a documented revision.

## Development rules

- Work incrementally, beginning with Phase 1. Do not jump to a polished dashboard or claim predictions before the data and validation engine exist.
- Use Python, a conventional src package layout, typed interfaces where useful, pinned/reproducible dependencies and small testable modules. Prefer pandas/NumPy, SciPy/statsmodels, scikit-learn, Parquet, Streamlit and Plotly unless a documented reason justifies alternatives.
- Provide documented local commands and configuration defaults. Keep data ingestion, feature generation, training, inference, evaluation and rendering separate.
- Prefer free official or reputable sources. Verify actual access, schema, rate limits, terms, coverage and timestamps. Do not fabricate historical prices, API responses, correlations or forecast outputs. Synthetic fixtures are allowed only in tests and clearly labelled demonstrations.
- Keep raw and restricted data, secrets, local environments and large generated files out of Git. Never place credentials in source, logs or published artifacts. Public repository content may be visible to anyone. Do not change repository visibility, buy services, deploy externally or enable new permissions without explicit authorisation.
- No wallet integration, trade execution, leverage or personalised recommendations.

## Statistical guardrails

- Forecast horizons are 7, 30, 90, 180, 365 and 730 calendar days. Target forward log returns, then convert predictive quantiles into USD prices.
- Use point-in-time release/vintage data and a fixed documented UTC cutoff. Every feature must have been available at its forecast origin. No future interpolation, revised data masquerading as historical releases, global preprocessing, or leakage from unmatured labels.
- Use chronological nested walk-forward validation, purged overlapping labels, honest baselines and a final untouched holdout. Quantify uncertainty and control multiple testing. Compare on matched test samples; do not optimise on the final holdout.
- Include halving, subsidy, issuance and supply features without hard-coded market phases or using future realised halving dates. Report the small number of independent cycles.
- Separate descriptive correlation heatmaps from forecast contribution heatmaps; no manually invented bullish/bearish ratings. Show missing or stale variables as unavailable, and withhold unsupported forecasts.
- Record forecast origin, horizon, model version, data snapshot, baseline, median, prediction intervals and directional probability if calibrated. Never overwrite past predictions to improve apparent results.

## Testing and delivery

Add tests for data schemas, duplicate and missing observations, time-zone/cutoff boundaries, point-in-time joins, leakage and label maturity, feature calculations, halving boundaries, forecast archive immutability and metric calculations. Mock network calls in unit tests; keep live integration checks optional. Run relevant tests and lint before reporting completion; explicitly report commands, results and anything not run. Prefer small commits; do not overwrite unrelated changes.

Update README and ROADMAP status only when acceptance criteria are actually met. Record assumptions, decisions, limitations and remaining blockers. When no evidence of incremental predictive skill exists, show baseline or unavailable rather than a persuasive but unsupported forecast.

## First implementation task

Implement Phase 1 only: scaffold package/config/tests, ingest BTC reference price and core FRED macro data, produce a reproducible point-in-time dataset and coverage report, and document exact setup/run commands. Treat historical vintages as a requirement for honest backtests; mark series without reliable availability metadata as unsuitable for predictive validation until resolved. Do not deploy or train a production forecasting model in this first task.
