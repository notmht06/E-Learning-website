# -*- coding: utf-8 -*-
"""Wave 0 regression tests for OTP-bound registration (Item 6) and admin auth hardening (Item 7)."""
import asyncio
import uuid
from unittest.mock import patch

from sqlalchemy import select, update

from backend.app.core.config import settings
from backend.app.core.sms_provider import sms_provider
from backend.app.models.database import async_session
from backend.app.models.models import User


def _unique_phone(prefix="0915"):
    return f"{prefix}{uuid.uuid4().int % 10000000:07d}"


def test_register_creates_no_user_and_returns_no_token_until_otp_verified(client):
    """POST /register must create zero DB rows and issue no access_token before OTP verification."""
    phone = _unique_phone("0914")
    password = "StrongUserPass#2026"

    reg_res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "پژوهشگر آزمون", "phone": phone, "password": password},
    )
    assert reg_res.status_code == 200, reg_res.text
    body = reg_res.json()
    assert body["otp_required"] is True
    assert "access_token" not in body
    reg_token = body["registration_token"]
    assert reg_token.startswith("reg_")
    code = body.get("mock_code") or sms_provider.last_sent.get(phone)
    assert code and len(str(code)) == 6

    # Confirm zero User row exists in DB before OTP verification
    async def _find_user():
        async with async_session() as s:
            return (await s.execute(select(User).where(User.mobile == phone))).scalar_one_or_none()

    assert asyncio.run(_find_user()) is None

    # Wrong token or missing token must fail with 401
    wrong_tok = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": phone, "code": str(code), "registration_token": "reg_invalid_token_xyz"},
    )
    assert wrong_tok.status_code == 401

    without_tok = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": phone, "code": str(code)},
    )
    assert without_tok.status_code == 401

    # Confirm mock_code is never returned in production mode
    async def _fake_send_ok(_phone, _code):
        return {"dispatched": True}

    prod_phone = _unique_phone("0916")
    with (
        patch.object(settings, "ENVIRONMENT", "production"),
        patch.dict("os.environ", {"TESTING": "0"}),
        patch.object(sms_provider, "send_otp_sms", new=_fake_send_ok),
    ):
        prod_reg = client.post(
            "/api/v1/auth/register",
            json={"full_name": "تست تولید", "phone": prod_phone, "password": password},
        )
    assert prod_reg.status_code == 200, prod_reg.text
    assert prod_reg.json().get("mock_code") is None
    assert "access_token" not in prod_reg.json()

    # Valid verification creates user with bound password and returns access_token
    ok_res = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": phone, "code": str(code), "registration_token": reg_token},
    )
    assert ok_res.status_code == 200, ok_res.text
    assert ok_res.json().get("access_token")
    assert asyncio.run(_find_user()) is not None

    # Replaying the consumed registration_token must fail with 401
    replay_res = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": phone, "code": str(code), "registration_token": reg_token},
    )
    assert replay_res.status_code == 401

    # Password login works with the password bound to the verified registration_token
    login_res = client.post("/api/v1/auth/login", json={"phone": phone, "password": password})
    assert login_res.status_code == 200, login_res.text
    assert login_res.json().get("access_token")


def test_register_prevents_phone_hijacking_account_takeover(client):
    """
    Attacker initiates /register with victim's phone and attacker's password.
    Victim later logs in independently via /otp/send + /otp/verify.
    Attacker must NOT gain password login access and attacker's registration_token must NOT work.
    """
    victim_phone = _unique_phone("0917")
    attacker_password = "AttackerPassword#999"

    # 1. Attacker calls /register with victim's phone
    atk_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "مهاجم جعلی", "phone": victim_phone, "password": attacker_password},
    )
    assert atk_reg.status_code == 200, atk_reg.text
    atk_data = atk_reg.json()
    assert "access_token" not in atk_data
    atk_token = atk_data["registration_token"]

    # Confirm NO inactive/active user row exists for victim's phone
    async def _get_user():
        async with async_session() as s:
            return (await s.execute(select(User).where(User.mobile == victim_phone))).scalar_one_or_none()

    assert asyncio.run(_get_user()) is None

    # 2. Victim independently requests login OTP and verifies it
    send_res = client.post("/api/v1/auth/otp/send", json={"phone": victim_phone})
    assert send_res.status_code == 200, send_res.text
    victim_code = send_res.json().get("mock_code") or sms_provider.last_sent.get(victim_phone)
    assert victim_code

    # Attacker's registration_token cannot consume victim's login OTP
    cross_res = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": victim_phone, "code": str(victim_code), "registration_token": atk_token},
    )
    assert cross_res.status_code == 401

    # Victim verifies cleanly via Branch B
    vic_ver = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone": victim_phone, "code": str(victim_code), "full_name": "کاربر واقعی"},
    )
    assert vic_ver.status_code == 200, vic_ver.text
    assert vic_ver.json()["full_name"] == "کاربر واقعی"

    # 3. Attacker CANNOT log in using attacker's password
    atk_login = client.post(
        "/api/v1/auth/login",
        json={"phone": victim_phone, "password": attacker_password},
    )
    assert atk_login.status_code == 401

    # 4. Attacker CANNOT finalize old registration_token even with the original registration code
    atk_code = atk_data.get("mock_code")
    if atk_code:
        atk_finish = client.post(
            "/api/v1/auth/otp/verify",
            json={"phone": victim_phone, "code": str(atk_code), "registration_token": atk_token},
        )
        assert atk_finish.status_code == 400


def test_inactive_user_cannot_bypass_deactivation_via_otp(client):
    """Deactivated user accounts must be blocked (403) from logging in via OTP."""
    phone = _unique_phone("0919")
    send1 = client.post("/api/v1/auth/otp/send", json={"phone": phone})
    assert send1.status_code == 200
    code1 = send1.json().get("mock_code") or sms_provider.last_sent.get(phone)
    ver1 = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": str(code1)})
    assert ver1.status_code == 200

    # Deactivate account in DB
    async def _deactivate():
        async with async_session() as s:
            await s.execute(update(User).where(User.mobile == phone).values(is_active=False))
            await s.commit()

    asyncio.run(_deactivate())

    send2 = client.post("/api/v1/auth/otp/send", json={"phone": phone})
    if send2.status_code == 200:
        code2 = send2.json().get("mock_code") or sms_provider.last_sent.get(phone)
        ver2 = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": str(code2)})
        assert ver2.status_code == 403
    else:
        assert send2.status_code == 403
