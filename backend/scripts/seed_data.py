"""
Seed development sample records into DynamoDB tables (idempotent).

Usage (from backend/):
  python -m scripts.seed_data
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.aws.seed import seed_sample_data


def main():
    app = create_app()
    with app.app_context():
        seed_sample_data()
        print("Sample data seeded successfully (existing records preserved).")


if __name__ == "__main__":
    main()
