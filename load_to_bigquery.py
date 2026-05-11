"""
load_to_bigquery.py
--------------------
Loads the three paid media CSVs into BigQuery with explicit schemas.
Creates the `paid_media` dataset if it doesn't exist.

Usage:
  pip install google-cloud-bigquery db-dtypes pandas
  export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json
  python load_to_bigquery.py --project your-gcp-project-id
"""

import argparse
import os
from pathlib import Path

from google.cloud import bigquery
from google.cloud.exceptions import Conflict

# ── Schema definitions ────────────────────────────────────────────────────────

SCHEMAS = {
    "campaigns": [
        bigquery.SchemaField("campaign_id",   "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("channel",        "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("campaign_name",  "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("objective",      "STRING",  mode="NULLABLE"),
        bigquery.SchemaField("start_date",     "DATE",    mode="NULLABLE"),
        bigquery.SchemaField("end_date",       "DATE",    mode="NULLABLE"),
        bigquery.SchemaField("budget_type",    "STRING",  mode="NULLABLE"),
    ],
    "daily_performance": [
        bigquery.SchemaField("date",           "DATE",    mode="REQUIRED"),
        bigquery.SchemaField("campaign_id",    "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("channel",        "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("spend",          "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("impressions",    "INT64",   mode="NULLABLE"),
        bigquery.SchemaField("clicks",         "INT64",   mode="NULLABLE"),
        bigquery.SchemaField("conversions",    "INT64",   mode="NULLABLE"),
        bigquery.SchemaField("ctr",            "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("cpc",            "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("cpm",            "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("cvr",            "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("cpl",            "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("revenue",        "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("roas",           "FLOAT64", mode="NULLABLE"),
    ],
    "conversions": [
        bigquery.SchemaField("conversion_id",   "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("date",            "DATE",    mode="REQUIRED"),
        bigquery.SchemaField("campaign_id",     "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("channel",         "STRING",  mode="REQUIRED"),
        bigquery.SchemaField("conversion_type", "STRING",  mode="NULLABLE"),
        bigquery.SchemaField("revenue",         "FLOAT64", mode="NULLABLE"),
        bigquery.SchemaField("device",          "STRING",  mode="NULLABLE"),
        bigquery.SchemaField("region",          "STRING",  mode="NULLABLE"),
    ],
}

CSV_FILES = {
    "campaigns":         "data/campaigns.csv",
    "daily_performance": "data/daily_performance.csv",
    "conversions":       "data/conversions.csv",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def ensure_dataset(client: bigquery.Client, dataset_id: str) -> None:
    dataset_ref = bigquery.Dataset(f"{client.project}.{dataset_id}")
    dataset_ref.location = "US"
    try:
        client.create_dataset(dataset_ref)
        print(f"  Created dataset  {client.project}.{dataset_id}")
    except Conflict:
        print(f"  Dataset exists   {client.project}.{dataset_id}")


def load_table(
    client: bigquery.Client,
    dataset_id: str,
    table_name: str,
    csv_path: Path,
) -> None:
    table_ref = f"{client.project}.{dataset_id}.{table_name}"

    job_config = bigquery.LoadJobConfig(
        schema=SCHEMAS[table_name],
        source_format=bigquery.SourceFormat.CSV,
        skip_leading_rows=1,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )

    with open(csv_path, "rb") as f:
        job = client.load_table_from_file(f, table_ref, job_config=job_config)

    job.result()  # wait for completion

    table = client.get_table(table_ref)
    print(f"  Loaded {table.num_rows:>7,} rows  →  {table_ref}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Load paid media CSVs into BigQuery")
    parser.add_argument(
        "--project",
        default=os.environ.get("GOOGLE_CLOUD_PROJECT", "media-performance-dashboard"),
        help="GCP project ID (default: GOOGLE_CLOUD_PROJECT env var)",
    )
    parser.add_argument(
        "--dataset",
        default="paid_media",
        help="BigQuery dataset name (default: paid_media)",
    )
    args = parser.parse_args()

    client = bigquery.Client(project=args.project)
    print(f"\nProject : {args.project}")
    print(f"Dataset : {args.dataset}\n")

    ensure_dataset(client, args.dataset)
    print()

    base_dir = Path(__file__).parent
    for table_name, csv_rel in CSV_FILES.items():
        csv_path = base_dir / csv_rel
        if not csv_path.exists():
            raise FileNotFoundError(
                f"CSV not found: {csv_path}\n"
                "Run generate_paid_media_data.py first."
            )
        load_table(client, args.dataset, table_name, csv_path)

    print("\nAll tables loaded successfully.")


if __name__ == "__main__":
    main()
