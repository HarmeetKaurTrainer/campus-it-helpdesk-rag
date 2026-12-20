"""P7: local teaching-demo authentication and role permissions."""
import hashlib
import hmac
import os
import secrets
from pathlib import Path

ITERATIONS = 600_000
ENV_PATH = Path(__file__).with_name(".env")
ACCOUNTS = {"student": "DEMO_STUDENT_PASSWORD_HASH", "staff": "DEMO_STAFF_PASSWORD_HASH"}
PERMISSIONS = {"guest": (), "student": ("student",), "staff": ("student", "staff")}


def permitted_levels(role):
    # Unknown roles and unauthenticated guests are denied by default.
    return list(PERMISSIONS.get(role, ()))


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2-sha256:{ITERATIONS}:{salt}:{digest.hex()}"


def verify_password(password, encoded):
    if not encoded or not password or len(password) > 256:
        return False
    try:
        scheme, rounds, salt, digest = encoded.split(":")
        if scheme != "pbkdf2-sha256" or int(rounds) != ITERATIONS or len(salt) != 32:
            return False
        calculated = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
        return hmac.compare_digest(calculated.hex(), digest)
    except (ValueError, TypeError):
        return False


def authenticate(username, password, configured=None):
    # Credentials determine the server-side role, not a client-selected role.
    if configured is None:
        from dotenv import dotenv_values
        configured = {**dotenv_values(ENV_PATH), **os.environ}
    key = ACCOUNTS.get(username)
    if key and verify_password(password, configured.get(key)):
        return username
    return None
