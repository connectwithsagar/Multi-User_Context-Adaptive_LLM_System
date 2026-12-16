"""Operator-provisioned account credentials; never trust an editable username."""
import hashlib
import hmac
import json
import re
import secrets

USERNAME = re.compile(r"[a-z0-9][a-z0-9_.-]{2,47}\Z")
SCRYPT_N = 2**15
MAX_PASSWORD = 256
DUMMY_SALT = bytes(16)


def valid_username(username):
    return isinstance(username, str) and USERNAME.fullmatch(username) is not None


def _derive(password, salt):
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=8, p=1,
        dklen=32, maxmem=64 * 1024 * 1024,
    )


def hash_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= MAX_PASSWORD:
        raise ValueError("Password must be 12–256 characters.")
    salt = secrets.token_bytes(16)
    return f"scrypt-v1:{salt.hex()}:{_derive(password, salt).hex()}"


def parse_hash(encoded):
    if not isinstance(encoded, str):
        raise ValueError("Password hash must be a string.")
    parts = encoded.split(":")
    if len(parts) != 3 or parts[0] != "scrypt-v1":
        raise ValueError("Invalid password hash format.")
    salt, digest = bytes.fromhex(parts[1]), bytes.fromhex(parts[2])
    if len(salt) != 16 or len(digest) != 32:
        raise ValueError("Invalid password hash size.")
    return salt, digest


class Accounts:
    def __init__(self, encoded):
        try:
            users = json.loads(encoded)
            if not isinstance(users, dict) or not 1 <= len(users) <= 100:
                raise ValueError()
            if any(not valid_username(name) for name in users):
                raise ValueError()
            self._users = {name: parse_hash(value) for name, value in users.items()}
        except (ValueError, TypeError) as exc:
            raise ValueError("APP_USERS_JSON must contain 1–100 valid usernames and scrypt-v1 password hashes.") from None

    def contains(self, username):
        return valid_username(username) and username in self._users

    def authenticate(self, username, password):
        if not isinstance(password, str) or len(password) > MAX_PASSWORD:
            return False
        known = self.contains(username)
        salt, digest = self._users[username] if known else (DUMMY_SALT, bytes(32))
        result = hmac.compare_digest(_derive(password, salt), digest)
        return known and result
