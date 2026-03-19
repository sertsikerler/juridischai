"""
Authentication module for Legal AI SaaS
User registration, login, and session management
"""

import hashlib
import secrets
import logging
from database import create_user, get_user_by_email, get_user_by_id

logger = logging.getLogger(__name__)


def _hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """Hash a password with a salt using SHA-256. Returns (hash, salt)."""
    if salt is None:
        salt = secrets.token_hex(16)
    pw_hash = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}${pw_hash}", salt


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored hash."""
    try:
        salt, expected_hash = stored_hash.split("$", 1)
        computed = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
        return secrets.compare_digest(computed, expected_hash)
    except (ValueError, AttributeError):
        return False


def register_user(email: str, password: str, full_name: str = "") -> dict:
    """
    Register a new user.
    Returns dict with 'success', 'message', and optionally 'user_id'.
    """
    email = email.strip().lower()
    if not email or not password:
        return {"success": False, "message": "E-mailadres en wachtwoord zijn verplicht."}
    if len(password) < 8:
        return {"success": False, "message": "Wachtwoord moet minimaal 8 tekens bevatten."}
    if "@" not in email or "." not in email:
        return {"success": False, "message": "Ongeldig e-mailadres."}

    existing = get_user_by_email(email)
    if existing:
        return {"success": False, "message": "Er bestaat al een account met dit e-mailadres."}

    password_hash, _ = _hash_password(password)
    user_id = create_user(email, password_hash, full_name.strip())

    if user_id:
        logger.info(f"New user registered: {email}")
        return {"success": True, "message": "Account succesvol aangemaakt!", "user_id": user_id}
    return {"success": False, "message": "Er is een fout opgetreden bij het aanmaken van uw account."}


def login_user(email: str, password: str) -> dict:
    """
    Authenticate a user.
    Returns dict with 'success', 'message', and optionally 'user'.
    """
    email = email.strip().lower()
    if not email or not password:
        return {"success": False, "message": "Vul uw e-mailadres en wachtwoord in."}

    user = get_user_by_email(email)
    if not user:
        return {"success": False, "message": "Ongeldig e-mailadres of wachtwoord."}

    if not _verify_password(password, user["password_hash"]):
        return {"success": False, "message": "Ongeldig e-mailadres of wachtwoord."}

    logger.info(f"User logged in: {email}")
    return {"success": True, "message": "Succesvol ingelogd!", "user": user}


def get_user_profile(user_id: int) -> dict | None:
    """Get full user profile."""
    return get_user_by_id(user_id)
