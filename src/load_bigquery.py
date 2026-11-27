"""Load the raw files into BigQuery so the dbt project can run with `--target bigquery`.

Usage:
    pip install google-cloud-bigquery
    gcloud auth application-default login
    export SW_GCP_PROJECT=<your-project-id>
    python src/load_bigquery.py
    cd dbt && dbt build --profiles-dir . --target bigquery

Creates the `raw` dataset (tables: flights, t100_segments, t100_carrier_month, complaints).
Everything fits in BigQuery's free tier (about 0.5 GB stored).
"""
import os
from pathlib import Path

from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROJECT = os.environ["SW_GCP_PROJECT"]
DATASET = f"{PROJECT}.raw"

TABLES = {
    "flights": (sorted((RAW / "ontime").glob("*.parquet")), bigquery.SourceFormat.PARQUET),
    "t100_segments": (sorted((RAW / "t100").glob("*.parquet")), bigquery.SourceFormat.PARQUET),
    "t100_carrier_month": ([RAW / "t100_carrier_month.csv"], bigquery.SourceFormat.CSV),
    "complaints": ([RAW / "complaints.csv"], bigquery.SourceFormat.CSV),
}


def main() -> None:
    client = bigquery.Client(project=PROJECT)
    client.create_dataset(bigquery.Dataset(DATASET), exists_ok=True)
    for table, (files, fmt) in TABLES.items():
        table_id = f"{DATASET}.{table}"
        for i, f in enumerate(files):
            config = bigquery.LoadJobConfig(
                source_format=fmt,
                write_disposition="WRITE_TRUNCATE" if i == 0 else "WRITE_APPEND",
                autodetect=True,
                skip_leading_rows=1 if fmt == bigquery.SourceFormat.CSV else None,
            )
            with open(f, "rb") as fh:
                client.load_table_from_file(fh, table_id, job_config=config).result()
        print(f"{table_id}: {client.get_table(table_id).num_rows:,} rows from {len(files)} file(s)")


if __name__ == "__main__":
    main()
