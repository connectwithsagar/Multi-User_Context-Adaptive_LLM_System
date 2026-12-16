"""Generate a JSON account entry locally; no password is echoed."""
import getpass
import json
from auth import hash_password, valid_username


def main():
    name = input("Username (lowercase, 3–48 characters): ").strip()
    if not valid_username(name):
        raise SystemExit("Invalid username.")
    first = getpass.getpass("Password (minimum 12 characters): ")
    second = getpass.getpass("Confirm password: ")
    if first != second:
        raise SystemExit("Passwords do not match.")
    try:
        entry = hash_password(first)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(json.dumps({name: entry}))


if __name__ == "__main__":
    main()
