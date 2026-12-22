"""Compare the supplied answer sheet with results from the full dataset."""
import pandas as pd


def compare(results, adjusted, out):
    # Values transcribed from the attached sheet. These are comparison inputs.
    reference = [
        ("Q1 delivered orders", 316981, results[0].iloc[0, 0], 0),
        ("Q2 Bengaluru net GMV", 9607726.07, results[1].set_index("city").loc["Bengaluru", "net_gmv"], .01),
        ("Q2 Mumbai net GMV", 8717216.88, results[1].set_index("city").loc["Mumbai", "net_gmv"], .01),
        ("Q2 Hyderabad net GMV", 5141723.08, results[1].set_index("city").loc["Hyderabad", "net_gmv"], .01),
        ("Q2 Gurugram net GMV", 5109722.41, results[1].set_index("city").loc["Gurugram", "net_gmv"], .01),
        ("Q3 night orders", 8835, results[2].iloc[0]["night_orders"], 0),
        ("Q3 total orders", 52253, results[2].iloc[0]["total_orders_since_launch"], 0),
        ("Q3 night share %", 16.91, results[2].iloc[0]["night_share_pct"], .01),
        ("Q10 duplicates", 3702, results[9].iloc[0]["duplicate_rows_removed"], 0),
        ("Q11 UTC rows", 102224, results[10].iloc[0]["utc_rows"], 0),
        ("Q12 free night orders", 4720, results[11].set_index("experiment_group").loc["free_delivery", "night_orders"], 0),
        ("Q12 control night orders", 4115, results[11].set_index("experiment_group").loc["control", "night_orders"], 0),
        ("Q12 lift %", 13.64, results[11].iloc[0]["lift_pct"], .01),
    ]
    for question, column, values in [
        ("Q4", "aov_gmv", {"Night": 474.18, "Day": 575.27}),
        ("Q5", "on_time_pct", {"Night": 79.67, "Day": 66.99}),
        ("Q9", "refund_rate_pct", {"Night": 2.60, "Day": 1.93}),
    ]:
        index = {"Q4": 3, "Q5": 4, "Q6": 5, "Q9": 8}[question]
        actual = results[index].set_index("band")
        for band, value in values.items():
            reference.append((f"{question} {band} {column}", value, actual.loc[band, column], .01))
    reference.append(("Q8 repeat %", 39.53, results[7].iloc[0]["night_repeat_rate_pct"], .01))
    overall = adjusted[adjusted.city.isna()].set_index("band")
    for band, value in {"Night": -187.32, "Day": 94.69}.items():
        reference.append((f"Q6 {band} refund-adjusted CM/order", value,
                          overall.loc[band, "cm_per_order"], .01))
    reference.append(("Q7 Hyderabad refund-adjusted CM/order", -282.84,
                      adjusted[(adjusted.band == "Night") & (adjusted.city == "Hyderabad")]
                      .iloc[0]["cm_per_order"], .01))
    frame = pd.DataFrame(reference, columns=["metric", "attached_value", "dataset_value", "tolerance"])
    frame["difference"] = frame.dataset_value - frame.attached_value
    frame["matches"] = frame.difference.abs() <= frame.tolerance + 1e-9
    frame.to_csv(out / "attachment_comparison.csv", index=False)
