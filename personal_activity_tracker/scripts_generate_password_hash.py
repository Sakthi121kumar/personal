# Run locally: python scripts_generate_password_hash.py
import getpass, bcrypt
password = getpass.getpass("Choose your tracker password: ")
if len(password) < 12:
    raise SystemExit("Use at least 12 characters.")
print(bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode())
