"""Local SQLite storage for bookings and email/phone OTP authentication."""

import hmac
import sqlite3
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parents[1] / "instance" / "booking_history.sqlite3"


def _connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with _connect() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference TEXT NOT NULL UNIQUE,
                owner_key TEXT NOT NULL,
                room_id TEXT NOT NULL,
                room_name TEXT NOT NULL,
                guest_name TEXT NOT NULL,
                guest_age INTEGER NOT NULL,
                guest_email TEXT NOT NULL DEFAULT '',
                guest_address TEXT NOT NULL DEFAULT '',
                mobile TEXT NOT NULL,
                check_in TEXT NOT NULL,
                check_out TEXT NOT NULL,
                guests INTEGER NOT NULL,
                nights INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        columns = {row['name'] for row in connection.execute("PRAGMA table_info(bookings)")}
        if 'guest_email' not in columns:
            connection.execute("ALTER TABLE bookings ADD COLUMN guest_email TEXT NOT NULL DEFAULT ''")
        if 'guest_address' not in columns:
            connection.execute("ALTER TABLE bookings ADD COLUMN guest_address TEXT NOT NULL DEFAULT ''")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS guest_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                full_name TEXT NOT NULL,
                mobile TEXT NOT NULL,
                mobile_key TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS auth_otps (
                identity TEXT NOT NULL,
                purpose TEXT NOT NULL,
                code_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                issued_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                full_name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                mobile TEXT NOT NULL DEFAULT '',
                PRIMARY KEY(identity, purpose)
            )"""
        )


def create_booking(booking):
    init_db()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO bookings
               (reference, owner_key, room_id, room_name, guest_name, guest_age,
                guest_email, guest_address, mobile, check_in, check_out, guests, nights, total)
               VALUES (:reference, :owner_key, :room_id, :room_name, :guest_name,
                       :guest_age, :guest_email, :guest_address, :mobile, :check_in,
                       :check_out, :guests, :nights, :total)""",
            booking,
        )


def get_bookings(owner_key):
    init_db()
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM bookings WHERE owner_key = ? ORDER BY created_at DESC, id DESC",
            (owner_key,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_user_by_email(email):
    init_db()
    with _connect() as connection:
        row = connection.execute("SELECT * FROM guest_users WHERE email = ? COLLATE NOCASE", (email,)).fetchone()
    return dict(row) if row else None


def get_user_by_mobile_key(mobile_key):
    init_db()
    with _connect() as connection:
        row = connection.execute("SELECT * FROM guest_users WHERE mobile_key = ?", (mobile_key,)).fetchone()
    return dict(row) if row else None


def create_user(email, full_name, mobile, mobile_key):
    init_db()
    try:
        with _connect() as connection:
            connection.execute(
                "INSERT INTO guest_users (email, full_name, mobile, mobile_key) VALUES (?, ?, ?, ?)",
                (email, full_name, mobile, mobile_key),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def save_otp(identity, purpose, code_hash, expires_at, issued_at, *, full_name='', email='', mobile=''):
    init_db()
    with _connect() as connection:
        existing = connection.execute(
            "SELECT issued_at FROM auth_otps WHERE identity = ? AND purpose = ?",
            (identity, purpose),
        ).fetchone()
        if existing and issued_at - existing['issued_at'] < 60:
            return False
        connection.execute(
            """INSERT INTO auth_otps
               (identity, purpose, code_hash, expires_at, issued_at, attempts, full_name, email, mobile)
               VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)
               ON CONFLICT(identity, purpose) DO UPDATE SET
                 code_hash=excluded.code_hash, expires_at=excluded.expires_at,
                 issued_at=excluded.issued_at, attempts=0, full_name=excluded.full_name,
                 email=excluded.email, mobile=excluded.mobile""",
            (identity, purpose, code_hash, expires_at, issued_at, full_name, email, mobile),
        )
    return True


def get_otp(identity, purpose):
    init_db()
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM auth_otps WHERE identity = ? AND purpose = ?",
            (identity, purpose),
        ).fetchone()
    return dict(row) if row else None


def delete_otp(identity, purpose):
    init_db()
    with _connect() as connection:
        connection.execute("DELETE FROM auth_otps WHERE identity = ? AND purpose = ?", (identity, purpose))


def check_otp(identity, purpose, submitted_hash, now):
    init_db()
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM auth_otps WHERE identity = ? AND purpose = ?",
            (identity, purpose),
        ).fetchone()
        if not row or row['expires_at'] < now or row['attempts'] >= 5:
            connection.execute("DELETE FROM auth_otps WHERE identity = ? AND purpose = ?", (identity, purpose))
            return None
        if not hmac.compare_digest(row['code_hash'], submitted_hash):
            connection.execute(
                "UPDATE auth_otps SET attempts = attempts + 1 WHERE identity = ? AND purpose = ?",
                (identity, purpose),
            )
            return None
        result = dict(row)
        connection.execute("DELETE FROM auth_otps WHERE identity = ? AND purpose = ?", (identity, purpose))
    return result
