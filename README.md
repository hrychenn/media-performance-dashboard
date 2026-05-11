# Paid Media Performance Dashboard

A end-to-end paid media analytics pipeline built as a portfolio project for paid media analytics and data intelligence roles. Synthetic data simulates 90 days of multi-channel campaign performance across Google Ads, Meta, and TikTok, with injected anomalies for QA validation.

**Live Dashboard:** _[Looker Studio link — coming soon]_

---

## Pipeline Overview

```
generate_paid_media_data.py
        │
        ▼
   data/*.csv
        │
        ▼
load_to_bigquery.py  ──►  BigQuery (paid_media dataset)
                                │
                          sql/01–04.sql
                          (views / transforms)
                                │
                    ┌───────────┴───────────┐
                    ▼                       ▼
             qa_checks.ipynb        Looker Studio
             (anomaly QA)           (dashboard)
```

---

## Repository Structure

```
/
├── data/                        # Generated CSVs (gitignored)
├── sql/
│   ├── 01_core_metrics.sql      # Daily KPIs per campaign
│   ├── 02_channel_weekly.sql    # Channel × ISO-week rollup (Looker Studio source)
│   ├── 03_anomaly_flags.sql     # QA: zero spend, CPC spikes, CTR drops
│   └── 04_conversion_summary.sql# Conversions by channel + type + device
├── outputs/                     # QA plots (gitignored)
├── generate_paid_media_data.py  # Synthetic data generator
├── load_to_bigquery.py          # CSV → BigQuery loader
├── qa_checks.ipynb              # Anomaly QA notebook
├── requirements.txt
└── README.md
```

---

## Table Schemas

### `paid_media.campaigns`
| Column | Type | Description |
|---|---|---|
| campaign_id | STRING | Primary key (e.g. CMP001) |
| channel | STRING | Google Ads, Meta, or TikTok |
| campaign_name | STRING | Campaign name |
| objective | STRING | awareness or conversions |
| start_date | DATE | Campaign start |
| end_date | DATE | Campaign end |
| budget_type | STRING | daily or lifetime |

### `paid_media.daily_performance`
| Column | Type | Description |
|---|---|---|
| date | DATE | Performance date |
| campaign_id | STRING | Foreign key → campaigns |
| channel | STRING | Google Ads, Meta, or TikTok |
| spend | FLOAT64 | Daily spend ($) |
| impressions | INT64 | Ad impressions |
| clicks | INT64 | Clicks |
| conversions | INT64 | Conversion events |
| ctr | FLOAT64 | Click-through rate |
| cpc | FLOAT64 | Cost per click ($) |
| cpm | FLOAT64 | Cost per 1,000 impressions ($) |
| cvr | FLOAT64 | Conversion rate |
| cpl | FLOAT64 | Cost per lead ($) |
| revenue | FLOAT64 | Attributed revenue ($) |
| roas | FLOAT64 | Return on ad spend |

### `paid_media.conversions`
| Column | Type | Description |
|---|---|---|
| conversion_id | STRING | Primary key (e.g. CV000001) |
| date | DATE | Conversion date |
| campaign_id | STRING | Foreign key → campaigns |
| channel | STRING | Google Ads, Meta, or TikTok |
| conversion_type | STRING | purchase, lead_form, add_to_cart, sign_up |
| revenue | FLOAT64 | Revenue for purchases, 0 otherwise |
| device | STRING | mobile, desktop, or tablet |
| region | STRING | US region |

---

## Injected Anomalies (QA)

Three anomaly types are deliberately seeded into the data for the QA notebook to catch:

| Anomaly | Count | Simulation |
|---|---|---|
| Zero-spend days | 3 | Billing gap / tracking outage |
| Spend spikes | 2 | 3× budget error or auction surge |
| CTR drop (Meta) | — | Creative fatigue after 2024-03-10 |

The `anomaly_flags` view flags all three types using 30-day trailing window averages.

---

## Setup

### Prerequisites
- Python 3.10+
- A GCP project with BigQuery API enabled
- `gcloud` CLI installed and authenticated

### Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Authenticate with GCP

```bash
gcloud auth application-default login
gcloud config set project YOUR_GCP_PROJECT_ID
gcloud auth application-default set-quota-project YOUR_GCP_PROJECT_ID
```

### Run order

**1. Generate synthetic data**
```bash
python generate_paid_media_data.py
```

**2. Load to BigQuery**
```bash
python load_to_bigquery.py --project YOUR_GCP_PROJECT_ID
```

**3. Deploy SQL views**

Run each file in the BigQuery console (console.cloud.google.com/bigquery) in order:
- `sql/01_core_metrics.sql`
- `sql/02_channel_weekly.sql`
- `sql/03_anomaly_flags.sql`
- `sql/04_conversion_summary.sql`

**4. Run QA notebook**
```bash
jupyter notebook qa_checks.ipynb
```

---

## Dashboard

The Looker Studio dashboard connects to the `channel_weekly` view and includes:
- Spend and ROAS trends by channel
- Weekly CTR and CVR comparison
- Anomaly flag summary
- Conversion breakdown by type and device

**Link:** _[Looker Studio link — coming soon]_
