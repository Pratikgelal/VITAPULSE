"""app/models/password_reset.py — OTP storage for the Forgot Password flow.

OTP codes are never stored in plaintext — only a SHA-256 hash. A fresh
row is created on every "send code" request; previous unverified rows
for that user are invalidated so only the newest code is ever valid.
"""
import hashlib
import secrets
from datetime import datetime, timedelta
from app.models.base_model import BaseModel


def _hash_otp(code: str) -> str:
    return hashlib.sha256(code.encode('utf-8')).hexdigest()


def generate_otp(length: int = 6) -> str:
    """Cryptographically-random numeric OTP, e.g. '042918'."""
    return ''.join(str(secrets.randbelow(10)) for _ in range(length))


class PasswordResetModel(BaseModel):
    TABLE = 'password_resets'

    @classmethod
    def create(cls, user_id: int, otp_code: str, expiry_seconds: int = 120):
        """Invalidate any previous codes for this user, then store a new one."""
        cls.execute('DELETE FROM password_resets WHERE user_id=%s', (user_id,))
        expires_at = datetime.now() + timedelta(seconds=expiry_seconds)
        return cls.execute(
            'INSERT INTO password_resets(user_id, otp_hash, expires_at, verified, attempts, created_at) '
            'VALUES(%s,%s,%s,0,0,NOW())',
            (user_id, _hash_otp(otp_code), expires_at)
        )

    @classmethod
    def latest_for_user(cls, user_id: int):
        return cls.fetch_one(
            'SELECT * FROM password_resets WHERE user_id=%s ORDER BY created_at DESC LIMIT 1',
            (user_id,)
        )

    @classmethod
    def verify(cls, user_id: int, otp_code: str, max_attempts: int = 5):
        """Returns ('ok' | 'expired' | 'too_many_attempts' | 'invalid' | 'none')."""
        row = cls.latest_for_user(user_id)
        if not row:
            return 'none'
        if row['attempts'] >= max_attempts:
            return 'too_many_attempts'
        if datetime.now() > row['expires_at']:
            return 'expired'

        if _hash_otp(otp_code) == row['otp_hash']:
            cls.execute('UPDATE password_resets SET verified=1 WHERE id=%s', (row['id'],))
            return 'ok'

        cls.execute('UPDATE password_resets SET attempts=attempts+1 WHERE id=%s', (row['id'],))
        return 'invalid'

    @classmethod
    def is_verified(cls, user_id: int) -> bool:
        row = cls.latest_for_user(user_id)
        if not row:
            return False
        return bool(row['verified']) and datetime.now() <= (row['expires_at'] + timedelta(minutes=10))

    @classmethod
    def consume(cls, user_id: int):
        """Call after a successful password change — invalidates the code."""
        cls.execute('DELETE FROM password_resets WHERE user_id=%s', (user_id,))

    @classmethod
    def seconds_remaining(cls, user_id: int) -> int:
        row = cls.latest_for_user(user_id)
        if not row:
            return 0
        delta = (row['expires_at'] - datetime.now()).total_seconds()
        return max(0, int(delta))
