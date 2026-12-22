# Zippto Night Owl

Analysis of the 16-week order dataset and the free night-delivery experiment.

## Results

- [Decision and analysis report](report/analysis_report.md)
- [Twelve answers and their SQL](data/answer_table.csv) · [Excel version](data/zippto_answers_and_cleaning.xlsx)
- [Cleaning log](data/cleaning_log.csv) · [City mapping](data/city_mapping.csv)
- [Hourly and city economics](data/hour_city_economics.csv)
- [Experiment metrics](data/experiment_metrics.csv) · [Balance checks](data/randomisation_checks.csv) · [Weekly results](data/experiment_weekly.csv)
- [Attached answer-sheet comparison](data/attachment_comparison.csv) · [Refund-adjusted economics](data/refund_adjusted_economics.csv) · [Additional experiment outcomes](data/experiment_refund_adjusted.csv)
- [Streamlit dashboard](dashboard/streamlit_app.py) · [Offline dashboard](dashboard/zippto_dashboard.html)

The report includes the CFO memo, interpretation, limitations and AI judgment. The older PDF and offline dashboard are retained as historical exports. The Streamlit app reads the regenerated data.

## Reproduce

Install Python 3.11 or newer and the dependencies, then run from the repository root.

```sh
python -m pip install -r requirements.txt
python analysis/run_analysis.py --dataset path/to/zippto_night_owl_v1.1.zip
python -m streamlit run dashboard/streamlit_app.py
```

The runner also accepts an extracted dataset directory. It writes results to `data/` by default. Use `--output path` for a separate output directory. The dashboard expects the default directory. The original ZIP contains the raw files and cost inputs.

## Method

Run [cleaning SQL](sql/00_cleaning.sql), then [cost SQL](sql/04_costs_storenights.sql), then the individual `sql/q*.sql` queries from the extracted dataset directory in the same DuckDB connection. The runner handles this automatically.

Night is 00:00 inclusive to 04:00 exclusive IST. Day includes all other hours. Launch is 28 September 2026 at midnight IST. Orders are deduplicated by ID, preferring app records, and refunds are joined back to the original order. The 56-night service calendar includes every enabled store, even when it has no orders. Fixed costs are allocated across each city's night orders for reporting. The cost-sheet margin excludes refund adjustments, which can be explored in the dashboard.

Experiment estimates include every assigned user, including zero-order users. Confidence intervals use 2,000 user-level bootstrap draws with a fixed seed. Frequency among active users and AOV are conditional descriptive measures. Weekly trends use user-level slopes to account for repeated observations.

The attached answer sheet uses a smaller post-launch population without specifying a filter. The runner compares its values with the full dataset and separately reproduces its refund-adjusted margin definition. Additional experiment intervals use 2,500 user-level bootstrap draws.

## Deployment

The Streamlit app can be deployed with `dashboard/streamlit_app.py` as its entry point. A public GitHub repository and hosted dashboard require separate publication. No public URL is configured in this workspace.

The older scripts under `analysis/` are retained for provenance. Use `run_analysis.py` for the portable rebuild. Some historical generators contain machine-specific paths.
