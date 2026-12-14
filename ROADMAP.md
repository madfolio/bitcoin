# Development roadmap

Status: Phase 0 documentation established; implementation not started. Complete phases in order, with small reviewable changes and evidence for acceptance. Free or low-cost services are the default.

| Phase | Deliverable | Exit criteria |
| --- | --- | --- |
| 0 — Foundation | README, methodology, roadmap and agent instructions | Scope, horizons, research standards and hosting approach documented |
| 1 — Data | Python package, source adapters, configuration and Parquet store | At least BTC/USD and core freely available macro series ingested reproducibly; timestamp and vintage rules tested; source/coverage/quality report and missing-data handling |
| 2 — Correlations | Pearson/Spearman and lead-lag analysis | Real correlation matrix with sample sizes, uncertainty, multiple-testing controls, matched-period and rolling stability checks; no fictional data |
| 3 — Supply cycle | Halving, issuance and network features | Block-height calculations verified; point-in-time timing estimates; historical event and cycle sensitivity analysis; explicit small-sample limitations |
| 4 — Forecast engine | Baselines, regularised models, walk-forward validation | Per-horizon out-of-sample comparison, leakage tests, interval calibration and documented fallback policy; unsupported horizons clearly unavailable |
| 5 — Dashboard | Streamlit/Plotly interface | Current indicator heatmap, historical correlation matrix, price forecast fan chart, probabilities, halving view, data freshness and model performance; verified against stored artifacts |
| 6 — Deployment | GitHub Actions plus Streamlit Community Cloud candidate | Reproducible build; scheduled batch workflow; secure secrets; failure handling; persistent forecast history; access and data redistribution reviewed |
| 7 — Monitoring | Ongoing forecast evaluation | Matured forecasts scored without rewriting history; drift and data quality diagnostics; new candidates tested against frozen baselines |

## Phase 1 initial backlog

- Create Python project structure, dependency configuration, test suite and local command-line entry point.
- Add source registry with units, frequency, publication lag, vintage and licensing fields.
- Implement BTC/USD and core macro adapters, starting with US M2, Fed balance sheet, broad dollar index and US real yields; add Nasdaq and VIX if available.
- Evaluate availability of global M2 components, MVRV and futures carry; record access gaps, do not substitute undocumented proxies.
- Write validated point-in-time dataset and a coverage report; include offline test fixtures that are explicitly marked synthetic.
- Add halving block-height schedule and issuance feature tests early, with fuller cycle analysis in Phase 3.
- Document reproducible local setup and execution commands once working.

## Proposed layout

    bitcoin/
      README.md
      METHODOLOGY.md
      ROADMAP.md
      AGENTS.md
      pyproject.toml
      config/
        indicators.yaml
      src/bitcoin_intelligence/
        collection/
        features/
        correlations/
        halving/
        forecasting/
        backtesting/
      research/
      tests/
      data/                 # ignored or restricted by default
      forecasts/            # approved publication artifacts only
      app.py
      .github/workflows/

## Operating cadence (initial proposal)

Daily batch: collect available observations, validate, score matured forecasts, update signals and issue forecasts. Weekly: candidate model retraining if supported. Monthly: full research review and drift checks. Hourly prices or four-hour positioning refreshes may be added independently later, only if useful and within quotas. The dashboard reads saved outputs; do not train models per visitor. GitHub scheduled jobs are best-effort, not real-time guarantees.

## Decisions still open

Data access and redistribution, repository/dashboard privacy, actual hosting plan limits, forecast cutoff and exact price provider, storage for long-lived artifacts, and whether advanced derivatives data warrants cost. Resolve before the relevant implementation or deployment phase. No paid service, credentials, deployment or trading integration is authorised by this roadmap.
