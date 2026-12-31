"""
Secure operator CLI to provision an ADMIN account in DynamoDB.

Usage (PowerShell):
  $env:ADMIN_BOOTSTRAP_PASSWORD="YourStrongPassword123!"
  python -m scripts.create_admin --email admin@yourdomain.com --name "Platform Admin" --phone "+91 9800000000"

Never store production admin passwords in source code or repositories.
"""

import argparse
import getpass
import os
import sys
from app import create_app
from app.services.auth_service import AuthService
from app.utils.validators import validate_phone_number, validate_strong_password


def main():
    parser = argparse.ArgumentParser(description="Provision an ADMIN user in DynamoDB")
    parser.add_argument("--email", required=True, help="Administrator email address")
    parser.add_argument("--name", required=True, help="Administrator full name")
    parser.add_argument("--phone", required=True, help="Administrator phone number")
    args = parser.parse_args()

    password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD")
    if not password:
        password = getpass.getpass("Enter strong password for ADMIN: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("ERROR: Passwords do not match.", file=sys.stderr)
            sys.exit(1)

    validate_phone_number(args.phone)
    validate_strong_password(password)

    app = create_app()
    with app.app_context():
        created = AuthService.provision_admin(
            name=args.name,
            email=args.email,
            phone=args.phone,
            password=password,
        )
        print(
            f"Admin account provisioned cleanly: user_id={created['user_id']} email={created['email']}"
        )


if __name__ == "__main__":
    main()
