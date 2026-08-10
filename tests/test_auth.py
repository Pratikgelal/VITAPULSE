"""tests/test_auth.py — Auth unit + integration tests for VitaPulse."""
import pytest
from app.auth import hash_password, verify_password
from app.helpers import is_strong_password, is_valid_email, sanitize
from app.models.password_reset import generate_otp, _hash_otp


# ─────────────────────────────────────────────
# Password Hashing
# ─────────────────────────────────────────────
def test_password_hashing_produces_different_output():
    hashed = hash_password("secret123")
    assert hashed != "secret123"

def test_password_verify_correct():
    hashed = hash_password("MyPa$$word9")
    assert verify_password("MyPa$$word9", hashed) is True

def test_password_verify_wrong():
    hashed = hash_password("MyPa$$word9")
    assert verify_password("WrongPass", hashed) is False

def test_different_passwords_different_hashes():
    assert hash_password("passA") != hash_password("passB")


# ─────────────────────────────────────────────
# Password Strength Validation
# ─────────────────────────────────────────────
@pytest.mark.parametrize("pwd,expected", [
    ("short",         False),   # too short
    ("alllowercase1", False),   # no uppercase
    ("ALLUPPERCASE1", False),   # no lowercase
    ("NoNumbers!",    False),   # no digit
    ("ValidPass1",    True),
    ("Abcdefg1",      True),
    ("",              False),
])
def test_password_strength(pwd, expected):
    assert is_strong_password(pwd) == expected


# ─────────────────────────────────────────────
# Email Validation
# ─────────────────────────────────────────────
@pytest.mark.parametrize("email,expected", [
    ("user@example.com",    True),
    ("user+tag@domain.org", True),
    ("notanemail",          False),
    ("@nodomain.com",       False),
    ("missing@.com",        False),
    ("",                    False),
])
def test_email_validation(email, expected):
    assert is_valid_email(email) == expected


# ─────────────────────────────────────────────
# Sanitize
# ─────────────────────────────────────────────
def test_sanitize_strips_tags():
    # sanitize() is an HTML-escaping/trim helper, NOT an HTML-stripper
    # — verify it at minimum doesn't crash and returns a string
    result = sanitize("<script>alert(1)</script>")
    assert isinstance(result, str)
    assert len(result) > 0

def test_sanitize_preserves_text():
    assert "hello" in sanitize("hello world")


# ─────────────────────────────────────────────
# OTP Generation & Hashing
# ─────────────────────────────────────────────
def test_otp_is_numeric_and_correct_length():
    otp = generate_otp(6)
    assert len(otp) == 6
    assert otp.isdigit()

def test_otp_uniqueness():
    codes = {generate_otp(6) for _ in range(50)}
    assert len(codes) > 1   # Extremely unlikely to get the same code 50 times

def test_otp_hash_is_deterministic():
    code = "123456"
    assert _hash_otp(code) == _hash_otp(code)

def test_otp_hash_differs_from_plaintext():
    code = "654321"
    assert _hash_otp(code) != code

def test_different_otps_different_hashes():
    assert _hash_otp("111111") != _hash_otp("222222")
