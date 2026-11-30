from dao.user import UserDAO, UserSignup, UserLogin
from fastapi import HTTPException
import hashlib
import hmac
import os
import re

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8
HASH_ITERATIONS = 260_000


# ---- Password hashing (Python standard library, PBKDF2-SHA256) ----------------
# Stored format: pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>
# The plain password is never stored or returned.

def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ITERATIONS)
    return f"pbkdf2_sha256${HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    try:
        _, iterations, salt_hex, hash_hex = stored_hash.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, TypeError, AttributeError):
        return False
    # compare_digest takes the same time whether or not the hashes match
    return hmac.compare_digest(digest.hex(), hash_hex)


class UserHandler:
    # POST /api/v1/auth/signup
    def signup(self, user: UserSignup):
        first_name = user.first_name.strip()
        last_name = user.last_name.strip()
        email = user.email.strip().lower()

        if not first_name or not last_name:
            raise HTTPException(status_code=400, detail="First and last name are required.")
        if not EMAIL_PATTERN.match(email):
            raise HTTPException(status_code=400, detail="Enter a valid email address.")
        if len(user.password) < MIN_PASSWORD_LENGTH:
            raise HTTPException(
                status_code=400,
                detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")

        dao = UserDAO()
        new_user = dao.create_user(first_name, last_name, email, hash_password(user.password))
        if new_user is None:
            raise HTTPException(status_code=409, detail="An account with that email already exists.")
        return new_user

    # POST /api/v1/auth/login
    def login(self, credentials: UserLogin):
        email = credentials.email.strip().lower()

        dao = UserDAO()
        user = dao.get_user_by_email(email)

        # Same error for "no such email" and "wrong password",
        # so the API doesn't reveal which emails are registered.
        if user is None or not verify_password(credentials.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")

        user.pop("password_hash")
        return user
