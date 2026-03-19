"""
Database module for Legal AI SaaS
SQLite operations for users, pending payments, and manual Tikkie payment tracking
"""

import sqlite3
import os
import logging
from datetime import datetime
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(__file__), "legal_ai.db")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@contextmanager
def get_db():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        conn.close()


def init_db():
    """Initialize the database with required tables."""
    with get_db() as conn:
        # Users table (cleaned: no Stripe fields, no subscription fields)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Pending payments table for manual Tikkie payment tracking
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                document_name TEXT NOT NULL,
                document_path TEXT DEFAULT NULL,
                payment_status TEXT DEFAULT 'pending',
                tikkie_link TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                approved_at TIMESTAMP DEFAULT NULL,
                approved_by_admin TEXT DEFAULT NULL,
                analysis_results TEXT DEFAULT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Legacy payments table kept for history (old Stripe records)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                payment_type TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pending_user ON pending_payments(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pending_status ON pending_payments(payment_status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_payments_user ON payments(user_id)")
    logger.info("Database initialized successfully.")


# ──────────────────────────── User Operations ────────────────────────────

def create_user(email: str, password_hash: str, full_name: str = "") -> int | None:
    """Create a new user. Returns user id or None if email exists."""
    try:
        with get_db() as conn:
            cursor = conn.execute(
                "INSERT INTO users (email, password_hash, full_name) VALUES (?, ?, ?)",
                (email, password_hash, full_name),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        logger.warning(f"User with email {email} already exists.")
        return None


def get_user_by_email(email: str) -> dict | None:
    """Fetch user by email."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    """Fetch user by id."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


# ──────────────────────────── Pending Payment Operations ─────────────────

def create_pending_payment(user_id: int, document_name: str, document_path: str,
                            tikkie_link: str) -> int:
    """Create a pending payment request. Returns the payment ID."""
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO pending_payments
               (user_id, document_name, document_path, tikkie_link, payment_status)
               VALUES (?, ?, ?, ?, 'pending')""",
            (user_id, document_name, document_path, tikkie_link),
        )
        payment_id = cursor.lastrowid
        logger.info(f"Pending payment created: id={payment_id}, user={user_id}, doc={document_name}")
        return payment_id


def get_pending_payment(payment_id: int) -> dict | None:
    """Fetch a single pending payment by ID."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM pending_payments WHERE id = ?", (payment_id,)).fetchone()
        return dict(row) if row else None


def get_user_pending_payments(user_id: int) -> list[dict]:
    """Fetch all pending payments for a user, newest first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM pending_payments WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_all_pending_payments() -> list[dict]:
    """Fetch ALL pending payments (for admin panel), newest first."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT pp.*, u.email as user_email, u.full_name as user_name
            FROM pending_payments pp
            JOIN users u ON pp.user_id = u.id
            ORDER BY pp.created_at DESC
        """).fetchall()
        return [dict(r) for r in rows]


def get_pending_payments_by_status(status: str) -> list[dict]:
    """Fetch pending payments filtered by status (for admin panel)."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT pp.*, u.email as user_email, u.full_name as user_name
            FROM pending_payments pp
            JOIN users u ON pp.user_id = u.id
            WHERE pp.payment_status = ?
            ORDER BY pp.created_at DESC
        """, (status,)).fetchall()
        return [dict(r) for r in rows]


def approve_pending_payment(payment_id: int, admin_name: str = "admin") -> bool:
    """Approve a pending payment. Returns True if successful."""
    with get_db() as conn:
        result = conn.execute(
            """UPDATE pending_payments
               SET payment_status = 'approved',
                   approved_at = ?,
                   approved_by_admin = ?
               WHERE id = ? AND payment_status = 'pending'""",
            (datetime.now().isoformat(), admin_name, payment_id),
        )
        if result.rowcount > 0:
            logger.info(f"Payment {payment_id} approved by {admin_name}")
            return True
        return False


def reject_pending_payment(payment_id: int, admin_name: str = "admin") -> bool:
    """Reject a pending payment. Returns True if successful."""
    with get_db() as conn:
        result = conn.execute(
            """UPDATE pending_payments
               SET payment_status = 'rejected',
                   approved_at = ?,
                   approved_by_admin = ?
               WHERE id = ? AND payment_status = 'pending'""",
            (datetime.now().isoformat(), admin_name, payment_id),
        )
        if result.rowcount > 0:
            logger.info(f"Payment {payment_id} rejected by {admin_name}")
            return True
        return False


def update_payment_analysis_results(payment_id: int, results_json: str):
    """Store analysis results JSON for an approved payment."""
    with get_db() as conn:
        conn.execute(
            "UPDATE pending_payments SET analysis_results = ? WHERE id = ?",
            (results_json, payment_id),
        )


def is_payment_approved(payment_id: int) -> bool:
    """Check if a specific payment has been approved by admin."""
    payment = get_pending_payment(payment_id)
    if not payment:
        return False
    return payment["payment_status"] == "approved"


# ──────────────────────────── Analytics / Admin helpers ───────────────────

def get_payment_stats() -> dict:
    """Get simple analytics for admin dashboard."""
    with get_db() as conn:
        total = conn.execute("SELECT COUNT(*) as c FROM pending_payments").fetchone()["c"]
        pending = conn.execute(
            "SELECT COUNT(*) as c FROM pending_payments WHERE payment_status = 'pending'"
        ).fetchone()["c"]
        approved = conn.execute(
            "SELECT COUNT(*) as c FROM pending_payments WHERE payment_status = 'approved'"
        ).fetchone()["c"]
        rejected = conn.execute(
            "SELECT COUNT(*) as c FROM pending_payments WHERE payment_status = 'rejected'"
        ).fetchone()["c"]
        return {
            "total": total,
            "pending": pending,
            "approved": approved,
            "rejected": rejected,
        }


def get_user_payment_history(user_id: int) -> list[dict]:
    """Get payment history for a user (from pending_payments table)."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT id, document_name, payment_status, created_at, approved_at
            FROM pending_payments
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (user_id,)).fetchall()
        return [dict(r) for r in rows]


# Initialize DB on import
init_db()
