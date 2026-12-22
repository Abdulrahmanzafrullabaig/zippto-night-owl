# Zippto Night Owl · Decision report

[CFO memo](decision_memo.md) · [Dashboard](../dashboard/streamlit_app.py) · [Answer table with full SQL](../data/answer_table.csv)

## Reconciliation with the supplied answer sheet

The attached sheet agrees on the delivered, duplicate and UTC row counts. Its post-launch total of 52,253 differs from the 173,726 delivered orders returned by the full dataset under the brief’s date and cleaning rules. Its night count of 8,835 differs from 29,343. No additional filter is specified in the sheet, so the main answers retain the full population.

The [comparison](../data/attachment_comparison.csv) records the differences. For the sheet’s refund-adjusted margin formula, the [separate SQL](../sql/refund_adjusted_economics.sql) gives **−₹24.36** per night order and **₹94.88** per day order. The primary Q6 table uses the cost-sheet formula before refund adjustment. The attached values cannot be reproduced with either definition on the full dataset.

## Scope

The analysis covers 16 weeks beginning 3 August 2026. Night means 00:00–04:00 IST, with the end excluded. Since launch begins 28 September at 00:00 IST. All order metrics use delivered, deduplicated, non-test orders. Refunds are attributed to the original order.

## Data quality

The cleaning funnel reconciles 340,249 raw rows to 316,981 delivered orders. It removes 3,702 duplicate rows, 900 test orders, 10,005 refund rows and 8,661 cancellations. Refunds remain available in a linked table. The 102,224 UTC-stamped rows are converted to IST before date and hour classification. Thirteen city spellings map to four cities. There are no unmapped cities or unlinked refunds.

The [cleaning log](../data/cleaning_log.csv) and [city mapping](../data/city_mapping.csv) show the counts. The [cleaning SQL](../sql/00_cleaning.sql) uses integer week division to preserve the 16 seven-day periods.

## Twelve answers

Each link contains the query used to produce the answer. Amounts are in INR.

| Q | Answer | Query |
|---|---|---|
| 1 | 316,981 delivered orders | [SQL](../sql/q01_delivered_orders.sql) |
| 2 | Bengaluru 32,123,771.74; Mumbai 29,164,027.49; Gurugram 17,017,372.66; Hyderabad 16,815,852.52 net GMV | [SQL](../sql/q02_net_gmv_by_city.sql) |
| 3 | 16.89% night, 29,343 of 173,726 orders | [SQL](../sql/q03_night_share.sql) |
| 4 | Night 475.08 AOV; day 575.30 | [SQL](../sql/q04_aov.sql) |
| 5 | Night 80.31% on time; day 66.58% | [SQL](../sql/q05_ontime.sql) |
| 6 | Night −21.52 contribution per order; day +97.17 | [SQL](../sql/q06_contribution_margin.sql) |
| 7 | Hyderabad, −52.14 per night order | [SQL](../sql/q07_worst_city_night_margin.sql) |
| 8 | 85.72% of 8,968 night customers ordered at least twice | [SQL](../sql/q08_night_repeat_rate.sql) |
| 9 | Night 2.72% refunded GMV; day 1.81% | [SQL](../sql/q09_refund_rate.sql) |
| 10 | 3,702 duplicate rows removed | [SQL](../sql/q10_duplicates_removed.sql) |
| 11 | 102,224 raw UTC-stamped rows | [SQL](../sql/q11_utc_rows.sql) |
| 12 | Free 0.7467 and control 0.6501 night orders per assigned user, +14.85% lift | [SQL](../sql/q12_night_orders_per_user.sql) |

## Unit economics

Net revenue is 22% × (GMV − discount) + delivery fee. Subtract the hourly rider cost and ₹7 packaging per order. Night orders also bear the city’s share of fixed night store cost. The service calendar spans 56 nights across 16 enabled stores, at ₹2,300 per store-night. All 896 store-nights are included regardless of order volume.

Night net revenue was ₹3.34 million. Rider and packaging costs were ₹1.70 million and ₹0.21 million. Fixed store costs of ₹2.06 million made night contribution negative. All cities had negative night contribution at observed volumes. The [hour and city breakdown](../data/hour_city_economics.csv) provides the build-up. The cost-sheet formula excludes refund adjustments. Refund-adjusted sensitivities are available in the dashboard.

## Experiment

The analysis uses all 42,000 assigned users. Free delivery had 21,098 users and control had 20,902. The 50:50 sample-ratio check gave p=0.339, and city balance gave p=0.492. Pre-launch order counts showed no detectable difference (p=0.826). These checks support balance on observed measures.

| Metric | Free | Control | Difference, 95% CI | p |
|---|---:|---:|---:|---:|
| Night orders per assigned user | 0.7467 | 0.6501 | +0.0966 [0.0668, 0.1264] | <0.001 |
| Night conversion | 21.53% | 21.18% | +0.35 pp [−0.41, +1.14] | 0.377 |
| Orders per night-active user | 3.469 | 3.070 | +0.398 [0.329, 0.468] | <0.001 |
| Night AOV | 475.54 | 474.54 | +0.99 [−4.04, 6.28] | 0.708 |
| Night variable contribution per assigned user | 27.82 | 40.30 | −12.48 [−14.17, −10.83] | <0.001 |

The relative order lift was 14.85% with a 95% CI of 10.10% to 19.93%. Intervals use 2,000 bootstrap resamples of assigned users. Tests use user-level Welch tests or a delta method for ratios. Active-user frequency and AOV condition on post-assignment activity, so their comparisons are descriptive. Variable contribution excludes shared fixed store costs.

The [additional experiment table](../data/experiment_refund_adjusted.csv) includes all-order frequency, conversion, AOV and contribution, plus night contribution per order and per assigned user. These estimates apply the refund-adjusted formula and allocate fixed store costs across city night orders.

The weekly lift declined from about 36.6% in week 9 to approximately zero in week 16. The difference in linear trends was −0.00337 night orders per user per week (95% CI −0.00425 to −0.00250, p<0.001). This is consistent with a fading promotion effect. Eight weeks cannot establish long-term persistence or isolate novelty from other time-varying influences. See [metrics](../data/experiment_metrics.csv), [weekly results](../data/experiment_weekly.csv), [lift interval](../data/experiment_lift.csv) and [trend test](../data/experiment_trend.csv).

## Dashboard

The [Streamlit app](../dashboard/streamlit_app.py) offers city, hour band, week and experiment filters, with order, GMV, AOV, contribution, repeat and on-time views. Run it using the instructions in the [README](../README.md). A hosted URL is pending publication.

## AI judgment

AI helped write the portable runner, SQL changes and experiment checks. The pipeline was run against the supplied ZIP and its cleaning funnel, refund links, answer queries and dashboard startup were checked. One assumption in the existing cost logic used a minimum daily order count to infer service nights. That could miss an empty night. The corrected SQL generates the full service calendar. The first regenerated dashboard export also omitted cost columns, which a Streamlit startup test caught and the runner now includes.
