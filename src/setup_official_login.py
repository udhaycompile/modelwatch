"""Create private, local credentials for the ModelWatch showcase."""

import getpass
import json
import secrets
from pathlib import Path

from official_auth import password_hash


project = Path(__file__).resolve().parent.parent
secrets_file = project / ".streamlit" / "secrets.toml"
secrets_file.parent.mkdir(parents=True, exist_ok=True)

if secrets_file.exists():
    raise SystemExit(
        f"{secrets_file} already exists. Keep it safe; edit it carefully instead of overwriting it."
    )

username = input("Choose an officials login ID: ").strip()
if len(username) < 3:
    raise SystemExit("Please choose an ID with at least 3 characters.")

password = getpass.getpass("Choose a password (at least 10 characters): ")
confirmation = getpass.getpass("Type the password again: ")
if len(password) < 10:
    raise SystemExit("Please choose a password with at least 10 characters.")
if password != confirmation:
    raise SystemExit("The passwords did not match. Run the setup command again.")

salt = secrets.token_hex(16)
hashed = password_hash(password, salt)
toml = (
    "[official_login]\n"
    f"username = {json.dumps(username)}\n"
    f"salt = {json.dumps(salt)}\n"
    f"password_hash = {json.dumps(hashed)}\n"
)
secrets_file.write_text(toml, encoding="utf-8")
secrets_file.chmod(0o600)
print("Private showcase login created in .streamlit/secrets.toml")
print("Keep this file private. The password itself was not saved.")
