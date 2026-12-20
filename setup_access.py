"""Create private demo password hashes in the existing ignored .env file."""
import getpass
import os
from dotenv import set_key
from access_control import ENV_PATH, ACCOUNTS, hash_password


def main():
    if not ENV_PATH.exists():
        raise SystemExit("Create the existing database .env first.")
    passwords = {}
    for account in ACCOUNTS:
        password = getpass.getpass(f"Choose a unique demo password for {account} (12+ characters): ")
        confirmed = getpass.getpass("Confirm password: ")
        if not 12 <= len(password) <= 256 or password != confirmed:
            raise SystemExit("Password too short/long or confirmation mismatch; no changes saved.")
        passwords[account] = password
    if passwords["student"] == passwords["staff"]:
        raise SystemExit("Choose different passwords; no changes saved.")
    for account, key in ACCOUNTS.items():
        set_key(str(ENV_PATH), key, hash_password(passwords[account]))
    os.chmod(ENV_PATH, 0o600)
    print("Demo account hashes saved in .env (student and staff). No passwords printed.")


if __name__ == "__main__":
    main()
