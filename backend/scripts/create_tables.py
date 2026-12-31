"""
Create all required Amazon DynamoDB tables and GSIs idempotently.

Usage (from backend/):
  python -m scripts.create_tables
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.aws.dynamodb import get_dynamodb_client
from app.aws.schema import ensure_tables_exist


def main():
    app = create_app()
    with app.app_context():
        client = get_dynamodb_client()
        result = ensure_tables_exist(client, app.config)
        print("Created tables:", result["created"])
        print("Existing (skipped) tables:", result["skipped"])


if __name__ == "__main__":
    main()
