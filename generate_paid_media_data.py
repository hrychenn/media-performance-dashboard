"""
generate_paid_media_data.py
----------------------------
Generates 90 days of synthetic paid media data across Google Ads, Meta, and TikTok.
Outputs three CSVs ready to load into BigQuery:
  - campaigns.csv       (campaign metadata)
  - daily_performance.csv  (daily spend/impression/click/conversion metrics)
  - conversions.csv     (conversion-level events for attribution work)

Usage:
  pip install pandas numpy faker
  python generate_paid_media_data.py
"""

import pandas as pd
import numpy as np
from faker import Faker
from datetime import date, timedelta
import random
import os

fake = Faker()
rng = np.random.default_rng(seed=42)
random.seed(42)

# ── Config ────────────────────────────────────────────────────────────────────

START_DATE = date(2024, 1, 1)
END_DATE   = date(2024, 3, 31)   # 91 days
DATES      = [START_DATE + timedelta(d) for d in range((END_DATE - START_DATE).days + 1)]

CHANNELS = ["Google Ads", "Meta", "TikTok"]

# Realistic campaign archetypes per channel
CAMPAIGN_TEMPLATES = {
    "Google Ads": [
        {"name": "Brand - Search",        "objective": "conversions",  "avg_daily_spend": 320, "ctr_base": 0.055, "cvr_base": 0.08},
        {"name": "Non-Brand - Search",    "objective": "conversions",  "avg_daily_spend": 540, "ctr_base": 0.030, "cvr_base": 0.04},
        {"name": "Retargeting - Display", "objective": "conversions",  "avg_daily_spend": 180, "ctr_base": 0.008, "cvr_base": 0.06},
        {"name": "Prospecting - PMax",    "objective": "awareness",    "avg_daily_spend": 400, "ctr_base": 0.012, "cvr_base": 0.02},
    ],
    "Meta": [
        {"name": "Prospecting - TOF",     "objective": "awareness",    "avg_daily_spend": 500, "ctr_base": 0.018, "cvr_base": 0.015},
        {"name": "Retargeting - MOF",     "objective": "conversions",  "avg_daily_spend": 260, "ctr_base": 0.022, "cvr_base": 0.05},
        {"name": "Lookalike - LAL",       "objective": "conversions",  "avg_daily_spend": 300, "ctr_base": 0.020, "cvr_base": 0.03},
    ],
    "TikTok": [
        {"name": "Brand Awareness",       "objective": "awareness",    "avg_daily_spend": 250, "ctr_base": 0.010, "cvr_base": 0.01},
        {"name": "Product Demo",          "objective": "conversions",  "avg_daily_spend": 200, "ctr_base": 0.014, "cvr_base": 0.025},
    ],
}

CONVERSION_TYPES = ["purchase", "lead_form", "add_to_cart", "sign_up"]

# ── Helpers ───────────────────────────────────────────────────────────────────

def noisy(value, pct=0.20):
    """Apply ±pct random noise to a value."""
    return max(0, value * rng.uniform(1 - pct, 1 + pct))

def weekly_seasonality(d: date) -> float:
    """Weekends get ~20% lower spend; Tue–Thu peak slightly."""
    dow = d.weekday()  # 0=Mon
    factors = [1.02, 1.05, 1.08, 1.06, 1.00, 0.82, 0.78]
    return factors[dow]

def trend_multiplier(d: date, start: date) -> float:
    """Gradual 15% ramp-up over 90 days (typical campaign learning + scaling)."""
    day_num = (d - start).days
    return 1.0 + 0.15 * (day_num / 90)

def inject_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Inject realistic anomalies so your QA notebook has something to catch:
      - 3 random zero-spend days (tracking gap / billing pause)
      - 2 spend spikes (budget error or auction surge)
      - 1 CTR drop (creative fatigue)
    """
    df = df.copy()

    # Zero-spend days
    zero_idx = rng.choice(df.index, size=3, replace=False)
    df.loc[zero_idx, ["spend", "impressions", "clicks", "conversions"]] = 0

    # Spend spikes (3× normal)
    spike_idx = rng.choice(df.index, size=2, replace=False)
    df.loc[spike_idx, "spend"] *= 3.0
    df.loc[spike_idx, "impressions"] = (df.loc[spike_idx, "impressions"] * 2.5).astype(int)

    # CTR drop (creative fatigue on a Meta campaign, last 3 weeks)
    meta_rows = df[(df["channel"] == "Meta") & (df["date"] >= "2024-03-10")].index
    if len(meta_rows) > 0:
        df.loc[meta_rows, "clicks"] = (df.loc[meta_rows, "clicks"] * 0.55).round()

    return df

# ── Build campaigns table ─────────────────────────────────────────────────────

campaigns = []
campaign_id = 1
for channel, templates in CAMPAIGN_TEMPLATES.items():
    for t in templates:
        campaigns.append({
            "campaign_id":   f"CMP{campaign_id:03d}",
            "channel":       channel,
            "campaign_name": t["name"],
            "objective":     t["objective"],
            "start_date":    START_DATE.isoformat(),
            "end_date":      END_DATE.isoformat(),
            "budget_type":   random.choice(["daily", "lifetime"]),
            # store base rates for use in performance gen (dropped before CSV export)
            "_avg_daily_spend": t["avg_daily_spend"],
            "_ctr_base":        t["ctr_base"],
            "_cvr_base":        t["cvr_base"],
        })
        campaign_id += 1

campaigns_df = pd.DataFrame(campaigns)

# ── Build daily performance table ─────────────────────────────────────────────

rows = []
for _, camp in campaigns_df.iterrows():
    for d in DATES:
        season  = weekly_seasonality(d)
        trend   = trend_multiplier(d, START_DATE)
        spend   = round(noisy(camp["_avg_daily_spend"]) * season * trend, 2)

        # Derive impressions from CPM (channel-realistic ranges)
        cpm_map = {"Google Ads": noisy(8, 0.3), "Meta": noisy(12, 0.3), "TikTok": noisy(6, 0.3)}
        cpm         = cpm_map[camp["channel"]]
        impressions = int(spend / cpm * 1000)

        ctr         = noisy(camp["_ctr_base"], pct=0.25)
        clicks      = int(impressions * ctr)
        cvr         = noisy(camp["_cvr_base"], pct=0.30)
        conversions = int(clicks * cvr)

        rows.append({
            "date":         d.isoformat(),
            "campaign_id":  camp["campaign_id"],
            "channel":      camp["channel"],
            "spend":        spend,
            "impressions":  impressions,
            "clicks":       clicks,
            "conversions":  conversions,
        })

perf_df = pd.DataFrame(rows)
perf_df = inject_anomalies(perf_df)

# Derived KPIs (BigQuery will also compute these, but handy for local checks)
perf_df["ctr"]  = (perf_df["clicks"] / perf_df["impressions"].replace(0, np.nan)).round(4)
perf_df["cpc"]  = (perf_df["spend"] / perf_df["clicks"].replace(0, np.nan)).round(2)
perf_df["cpm"]  = (perf_df["spend"] / perf_df["impressions"].replace(0, np.nan) * 1000).round(2)
perf_df["cvr"]  = (perf_df["conversions"] / perf_df["clicks"].replace(0, np.nan)).round(4)
perf_df["cpl"]  = (perf_df["spend"] / perf_df["conversions"].replace(0, np.nan)).round(2)

# Revenue assumption for ROAS: avg order value varies by channel
aov_map = {"Google Ads": 85, "Meta": 72, "TikTok": 60}
perf_df["revenue"] = perf_df.apply(
    lambda r: round(r["conversions"] * noisy(aov_map.get(r["channel"], 75), pct=0.15), 2), axis=1
)
perf_df["roas"] = (perf_df["revenue"] / perf_df["spend"].replace(0, np.nan)).round(2)

# ── Build conversions table ───────────────────────────────────────────────────

conv_rows = []
conv_id = 1
for _, perf_row in perf_df[perf_df["conversions"] > 0].iterrows():
    for _ in range(int(perf_row["conversions"])):
        # Weight conversion types by channel
        if perf_row["channel"] == "Google Ads":
            conv_type = random.choices(CONVERSION_TYPES, weights=[50, 20, 20, 10])[0]
        elif perf_row["channel"] == "Meta":
            conv_type = random.choices(CONVERSION_TYPES, weights=[30, 25, 30, 15])[0]
        else:
            conv_type = random.choices(CONVERSION_TYPES, weights=[20, 15, 45, 20])[0]

        revenue = round(noisy(aov_map.get(perf_row["channel"], 75), pct=0.20), 2) \
                  if conv_type == "purchase" else 0.0

        conv_rows.append({
            "conversion_id": f"CV{conv_id:06d}",
            "date":          perf_row["date"],
            "campaign_id":   perf_row["campaign_id"],
            "channel":       perf_row["channel"],
            "conversion_type": conv_type,
            "revenue":       revenue,
            "device":        random.choices(["mobile", "desktop", "tablet"], weights=[60, 32, 8])[0],
            "region":        random.choice(["Northeast", "Southeast", "Midwest", "West", "Southwest"]),
        })
        conv_id += 1

conv_df = pd.DataFrame(conv_rows)

# ── Export ────────────────────────────────────────────────────────────────────

# Drop internal helper columns before saving
campaigns_export = campaigns_df.drop(columns=["_avg_daily_spend", "_ctr_base", "_cvr_base"])

os.makedirs("data", exist_ok=True)
campaigns_export.to_csv("data/campaigns.csv",          index=False)
perf_df.to_csv(         "data/daily_performance.csv",  index=False)
conv_df.to_csv(         "data/conversions.csv",         index=False)

# ── Summary ───────────────────────────────────────────────────────────────────

print("✓ Data generated successfully\n")
print(f"  campaigns.csv         {len(campaigns_export):>6} rows  ({len(campaigns_export.columns)} cols)")
print(f"  daily_performance.csv {len(perf_df):>6} rows  ({len(perf_df.columns)} cols)")
print(f"  conversions.csv       {len(conv_df):>6} rows  ({len(conv_df.columns)} cols)")
print()

total_spend   = perf_df["spend"].sum()
total_revenue = perf_df["revenue"].sum()
total_convs   = perf_df["conversions"].sum()

print("  Channel summary (90 days):")
summary = (
    perf_df.groupby("channel")
    .agg(spend=("spend","sum"), impressions=("impressions","sum"),
         clicks=("clicks","sum"), conversions=("conversions","sum"), revenue=("revenue","sum"))
    .assign(ctr=lambda d: (d.clicks/d.impressions).round(4),
            roas=lambda d: (d.revenue/d.spend).round(2))
)
print(summary[["spend","impressions","clicks","conversions","ctr","roas"]].to_string())
print()
print(f"  Total spend:    ${total_spend:,.0f}")
print(f"  Total revenue:  ${total_revenue:,.0f}")
print(f"  Overall ROAS:   {total_revenue/total_spend:.2f}x")
print(f"  Total convs:    {int(total_convs):,}")
print()
print("  Anomalies injected (for QA notebook to catch):")
print("    - 3 zero-spend days (billing gap simulation)")
print("    - 2 spend spike days (3× budget error)")
print("    - 1 CTR drop on Meta after 2024-03-10 (creative fatigue)")
print()
print("  Next step: load data/ into BigQuery")
print("    bq mk --dataset your_project:paid_media")
print("    bq load --autodetect paid_media.campaigns         data/campaigns.csv")
print("    bq load --autodetect paid_media.daily_performance data/daily_performance.csv")
print("    bq load --autodetect paid_media.conversions       data/conversions.csv")
