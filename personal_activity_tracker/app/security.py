
import os, hmac, bcrypt
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from fastapi import Request, HTTPException

def serializer():
    secret = os.environ.get("SESSION_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("SESSION_SECRET must be a random string of at least 32 characters.")
    return URLSafeTimedSerializer(secret, salt="personal-activity-session")

def verify_login(username, password):
    expected_user = os.environ.get("ADMIN_USERNAME", "")
    password_hash = os.environ.get("ADMIN_PASSWORD_HASH", "")
    if not expected_user or not password_hash:
        raise RuntimeError("Set ADMIN_USERNAME and ADMIN_PASSWORD_HASH.")
    try:
        user_ok = hmac.compare_digest(username, expected_user)
        pass_ok = bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
        return user_ok and pass_ok
    except (ValueError, TypeError):
        return False

def make_session(username):
    return serializer().dumps({"sub": username})

def current_user(request: Request):
    token = request.cookies.get("pat_session")
    if not token:
        raise HTTPException(status_code=401, detail="Please sign in.")
    try:
        data = serializer().loads(token, max_age=60 * 60 * 24 * 14)
        if not hmac.compare_digest(data.get("sub", ""), os.environ.get("ADMIN_USERNAME", "")):
            raise HTTPException(status_code=401, detail="Invalid session.")
        return data["sub"]
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=401, detail="Session expired. Please sign in.")
