"""
Payments module for Legal AI SaaS
Manual Tikkie payment system – replaces Stripe integration

Flow:
1. User uploads PDF → system shows Tikkie payment info
2. User pays via Tikkie → clicks "Ik heb betaald" (I Have Paid)
3. Admin verifies payment → clicks Approve
4. System triggers OpenAI analysis
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ──────────────────────────── Configuration ──────────────────────────────

TIKKIE_PAYMENT_LINK = os.getenv("TIKKIE_PAYMENT_LINK", "https://tikkie.me/pay/example123")
PAYMENT_AMOUNT_EUR = 5.00  # €5 per document analysis
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")


def get_tikkie_link() -> str:
    """Return the configured Tikkie payment link."""
    return TIKKIE_PAYMENT_LINK


def get_payment_amount() -> float:
    """Return the payment amount in EUR."""
    return PAYMENT_AMOUNT_EUR


def verify_admin_password(password: str) -> bool:
    """Verify admin password for the admin panel."""
    expected = ADMIN_PASSWORD
    if not expected:
        logger.warning("ADMIN_PASSWORD is not set in .env!")
        return False
    return password == expected
