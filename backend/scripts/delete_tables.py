"""
Safely delete platform DynamoDB tables ONLY when explicitly confirmed.

Usage (from backend/):
  python -m scripts.delete_tables --confirm-delete
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.aws.dynamodb import get_dynamodb_client
from app.aws.schema import build_table_definitions


def main():
    parser = argparse.ArgumentParser(description="Safely delete Food Delivery DynamoDB tables.")
    parser.add_argument(
        "--confirm-delete",
        action="store_true",
        help="Required flag acknowledging destructive table deletion.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip interactive prompt (requires --confirm-delete).",
    )
    args = parser.parse_args()

    if not args.confirm_delete:
        print("Aborted: pass --confirm-delete to authorize table deletion.")
        sys.exit(1)

    app = create_app()
    with app.app_context():
        table_names = [t["TableName"] for t in build_table_definitions(app.config)]
        if not args.yes:
            print("WARNING: About to permanently delete DynamoDB tables:", table_names)
            typed = input("Type DELETE to proceed: ").strip()
            if typed != "DELETE":
                print("Deletion cancelled.")
                sys.exit(0)

        client = get_dynamodb_client()
        existing = set(client.list_tables().get("TableNames", []))
        for name in table_names:
            if name in existing:
                client.delete_table(TableName=name)
                waiter = client.get_waiter("table_not_exists")
                waiter.wait(TableName=name, WaiterConfig={"Delay": 1, "MaxAttempts": 30})
                print(f"Deleted table: {name}")
            else:
                print(f"Skipped (not found): {name}")


if __name__ == "__main__":
    main()
