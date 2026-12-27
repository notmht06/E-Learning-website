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

    # Confirm mock_code is never returned in production mode (with simulated healthy Redis)
    from backend.app.core.redis_client import redis_service

    async def _fake_send_ok(_phone, _code):
        return {"dispatched": True}

    async def _fake_slot_ok(*_a, **_kw):
        return True, "OK", 1

    async def _fake_set_json_ok(*_a, **_kw):
        return True

    prod_phone = _unique_phone("0916")
    with (
        patch.object(settings, "ENVIRONMENT", "production"),
        patch.dict("os.environ", {"TESTING": "0"}),
        patch.object(sms_provider, "send_otp_sms", new=_fake_send_ok),
        patch.object(redis_service, "acquire_otp_send_slot", new=_fake_slot_ok),
        patch.object(redis_service, "set_json", new=_fake_set_json_ok),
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

    # 2. Simulate resend cooldown elapsed; victim independently requests login OTP and verifies it
    from backend.app.core.redis_client import redis_service
    asyncio.run(redis_service.delete(f"otp_cd:{victim_phone}"))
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
    # Deactivated account: /otp/send returns generic 200 without dispatching SMS or issuing OTP
    from backend.app.core.redis_client import redis_service
    asyncio.run(redis_service.delete(f"otp_cd:{phone}"))
    sms_before = sms_provider.send_count.get(phone, 0)
    send2 = client.post("/api/v1/auth/otp/send", json={"phone": phone})
    assert send2.status_code == 200, send2.text
    assert send2.json().get("mock_code") is None
    assert sms_provider.send_count.get(phone, 0) == sms_before
    assert asyncio.run(redis_service.get(f"otp:{phone}")) is None
    # Defense-in-depth: even if an OTP exists, /otp/verify must reject with 403
    from backend.app.services.auth_service import auth_service
    auth_service.request_otp(phone)
    forced_code = auth_service.get_pending_otp(phone)
    ver2 = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": str(forced_code)})
    assert ver2.status_code == 403


def test_production_seed_skips_admin_without_env_mobile_and_rejects_hardcoded_placeholder():
    """In production, unset ADMIN_INITIAL_MOBILE skips seeding; 09120000000/invalid/weak password raises RuntimeError."""
    import pytest
    from sqlalchemy import delete
    from backend.app.models.database import _seed_users_tx

    async def _run():
        async with async_session() as s:
            # 1a. Empty ADMIN_INITIAL_MOBILE with NO active admin must raise RuntimeError (never leave zero admins)
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", ""),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                await s.execute(update(User).where(User.role == "admin").values(is_active=False))
                with pytest.raises(RuntimeError):
                    await _seed_users_tx(s)
                found = (await s.execute(select(User).where(User.mobile == "09120000000", User.is_active == True))).scalar_one_or_none()  # noqa: E712
                assert found is None

            # 1b. Empty ADMIN_INITIAL_MOBILE with an existing active admin keeps it active and never seeds 09120000000
            await s.execute(delete(User).where(User.mobile == "09120000000"))
            existing_adm = User(
                id="adm-keep-01",
                mobile="09158880001",
                full_name="حجت الاسلام دکتر زنجیرزن حسینی",
                hashed_password="x",
                role="admin",
                wallet_balance="0 تومان",
                is_active=True,
            )
            s.add(existing_adm)
            await s.flush()
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", ""),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                await _seed_users_tx(s)
                assert (await s.execute(select(User).where(User.mobile == "09120000000"))).scalar_one_or_none() is None
                kept = (await s.execute(select(User).where(User.mobile == "09158880001"))).scalar_one()
                assert kept.is_active is True

            # 2. Hardcoded 09120000000 must raise RuntimeError in production
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", "09120000000"),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "09120000000", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                with pytest.raises(RuntimeError):
                    await _seed_users_tx(s)

            # 3. Invalid mobile format must raise RuntimeError
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", "12345"),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "12345", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                with pytest.raises(RuntimeError):
                    await _seed_users_tx(s)

            # 4. Weak/short/placeholder password must raise RuntimeError even with valid mobile
            for bad_pw in ("", "short", "admin_secret_2026", "REPLACE_WITH_STRONG_ADMIN_PASSWORD"):
                with (
                    patch.object(settings, "ENVIRONMENT", "production"),
                    patch.object(settings, "ADMIN_INITIAL_MOBILE", "09159990011"),
                    patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "09159990011", "ADMIN_INITIAL_PASSWORD": bad_pw}),
                ):
                    with pytest.raises(RuntimeError):
                        await _seed_users_tx(s)

            # 5. Valid mobile + strong password seeds admin with full official scholar identity
            #    (and avoids PK collision when adm-001 already belongs to another mobile)
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", "۰۹۱۵۹۹۹۰۰۱۱"),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "۰۹۱۵۹۹۹۰۰۱۱", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                await _seed_users_tx(s)
                adm = (await s.execute(select(User).where(User.mobile == "09159990011"))).scalar_one_or_none()
                assert adm is not None
                assert adm.role == "admin"
                assert adm.full_name == "حجت الاسلام دکتر زنجیرزن حسینی"

            # 6. Rotating ADMIN_INITIAL_MOBILE to a second number creates it first, then deactivates old seeded admin
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", "09159990022"),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "09159990022", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                await _seed_users_tx(s)
                await s.flush()
                adm1_after = (await s.execute(select(User).where(User.mobile == "09159990011"))).scalar_one()
                assert adm1_after.is_active is False
                adm2 = (await s.execute(select(User).where(User.mobile == "09159990022"))).scalar_one_or_none()
                assert adm2 is not None
                assert adm2.id != "adm-001"
                assert adm2.id.startswith("adm-")
                assert adm2.role == "admin"
                assert adm2.is_active is True
                assert adm2.full_name == "حجت الاسلام دکتر زنجیرزن حسینی"

            # 7. Rotating to an existing student mobile raises RuntimeError and keeps adm2 active
            with (
                patch.object(settings, "ENVIRONMENT", "production"),
                patch.object(settings, "ADMIN_INITIAL_MOBILE", "09123456789"),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": "09123456789", "ADMIN_INITIAL_PASSWORD": "StrongProdAdminPass#2026!"}),
            ):
                with pytest.raises(RuntimeError):
                    await _seed_users_tx(s)
                stu_after = (await s.execute(select(User).where(User.mobile == "09123456789"))).scalar_one()
                assert stu_after.role == "student"
                adm2_still = (await s.execute(select(User).where(User.mobile == "09159990022"))).scalar_one()
                assert adm2_still.is_active is True

            await s.rollback()

    asyncio.run(_run())


def test_admin_rotation_revokes_old_admin_sessions_and_blocks_student_promotion(client):
    """R7: Rotating ADMIN_INITIAL_MOBILE revokes prior seeded admin sessions; colliding student never promotes."""
    import pytest
    from sqlalchemy import delete
    from backend.app.models.database import _seed_users_tx
    from backend.app.models.models import UserSession

    m1 = _unique_phone("0916")
    m2 = _unique_phone("0917")
    pw = "RotatedAdminStrongPass!2026"

    async def _seed(mobile: str, password: str):
        async with async_session() as s:
            with (
                patch.object(settings, "ADMIN_INITIAL_MOBILE", mobile),
                patch.dict("os.environ", {"ADMIN_INITIAL_MOBILE": mobile, "ADMIN_INITIAL_PASSWORD": password}),
            ):
                await _seed_users_tx(s)
                await s.commit()

    async def _cleanup():
        async with async_session() as s:
            await s.execute(delete(UserSession).where(UserSession.user_id.in_(
                select(User.id).where(User.mobile.in_([m1, m2]))
            )))
            await s.execute(delete(User).where(User.mobile.in_([m1, m2])))
            # Re-enable dev baseline admin
            await s.execute(update(User).where(User.mobile == "09120000000").values(is_active=True))
            await s.commit()

    try:
        asyncio.run(_seed(m1, pw))
        old_login = client.post("/api/v1/auth/login", json={"phone": m1, "password": pw})
        assert old_login.status_code == 200, old_login.text
        old_tok = old_login.json()["access_token"]
        assert client.get("/api/v1/admin/students-overview", headers={"Authorization": f"Bearer {old_tok}"}).status_code == 200

        # Attempt rotation to existing student phone -> MUST fail and keep m1 active
        stu_login = client.post("/api/v1/auth/login", json={"phone": "09123456789", "password": "pass"})
        assert stu_login.status_code == 200
        stu_tok = stu_login.json()["access_token"]
        with pytest.raises(RuntimeError):
            asyncio.run(_seed("09123456789", pw))
        assert client.get("/api/v1/admin/students-overview", headers={"Authorization": f"Bearer {stu_tok}"}).status_code == 403
        assert client.get("/api/v1/admin/students-overview", headers={"Authorization": f"Bearer {old_tok}"}).status_code == 200

        # Valid rotation to fresh mobile m2 -> deactivates m1 & revokes its sessions
        asyncio.run(_seed(m2, pw))
        assert client.get("/api/v1/admin/students-overview", headers={"Authorization": f"Bearer {old_tok}"}).status_code in (401, 403)
        new_login = client.post("/api/v1/auth/login", json={"phone": m2, "password": pw})
        assert new_login.status_code == 200, new_login.text
        new_tok = new_login.json()["access_token"]
        assert client.get("/api/v1/admin/students-overview", headers={"Authorization": f"Bearer {new_tok}"}).status_code == 200
    finally:
        asyncio.run(_cleanup())


def test_per_phone_otp_cooldown_and_daily_cap_shared_across_register_and_send(client):
    """R6b: /register and /otp/send share atomic IP-independent cooldown and daily cap per phone."""
    bomb_phone = _unique_phone("0912")
    before = sms_provider.send_count.get(bomb_phone, 0)

    # 1. /register consumes slot #1; immediate /otp/send from a DIFFERENT IP must be 429
    r1 = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.0.1"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r1.status_code == 200, r1.text
    r_cd_send = client.post(
        "/api/v1/auth/otp/send",
        headers={"X-Real-IP": "10.0.0.2"},
        json={"phone": bomb_phone},
    )
    assert r_cd_send.status_code == 429, f"Expected cooldown 429 across /register->/otp/send, got {r_cd_send.status_code}"

    # 2. Immediate /register from another IP also returns 429
    r_cd_reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.0.3"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r_cd_reg.status_code == 429

    # 3. Exhaust remaining daily quota across alternating /otp/send and /register (different IPs)
    from backend.app.core.redis_client import redis_service
    limit = settings.OTP_DAILY_LIMIT_PER_PHONE
    for idx in range(2, limit + 1):
        asyncio.run(redis_service.delete(f"otp_cd:{bomb_phone}"))
        hdrs = {"X-Real-IP": f"10.0.1.{idx}"}
        if idx % 2 == 0:
            rx = client.post("/api/v1/auth/otp/send", headers=hdrs, json={"phone": bomb_phone})
        else:
            rx = client.post(
                "/api/v1/auth/register",
                headers=hdrs,
                json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
            )
        assert rx.status_code == 200, f"Slot {idx}/{limit} failed: {rx.status_code} {rx.text}"

    # 4. Next attempt AFTER cooldown expires must STILL be rejected with 429 (daily cap reached)
    asyncio.run(redis_service.delete(f"otp_cd:{bomb_phone}"))
    r_cap_send = client.post("/api/v1/auth/otp/send", headers={"X-Real-IP": "10.0.2.1"}, json={"phone": bomb_phone})
    r_cap_reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.2.2"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r_cap_send.status_code == 429, r_cap_send.text
    assert r_cap_reg.status_code == 429, r_cap_reg.text
    assert sms_provider.send_count.get(bomb_phone, 0) - before == limit


def test_admin_otp_login_is_blocked_on_send_and_verify(client):
    """R5: /otp/send returns identical generic 200 (no SMS, no OTP, no leak); verify & _verify_otp_tx enforce 403."""
    import pytest
    from backend.app.core.exceptions import AppException
    from backend.app.core.redis_client import redis_service
    from backend.app.services.auth_service import auth_service

    admin_mobile = "09120000000"
    unreg_mobile = _unique_phone("0919")
    asyncio.run(redis_service.delete(f"otp_cd:{admin_mobile}"))
    asyncio.run(redis_service.delete(f"otp_cd:{unreg_mobile}"))
    adm_sms_before = sms_provider.send_count.get(admin_mobile, 0)

    # 1. /otp/send must return identical status, keys, and message without dispatching SMS or storing OTP
    with patch.dict("os.environ", {"TESTING": "0"}), patch.object(settings, "ENVIRONMENT", "development"):
        adm_send = client.post("/api/v1/auth/otp/send", json={"phone": admin_mobile})
        unreg_send = client.post("/api/v1/auth/otp/send", json={"phone": unreg_mobile})
    assert adm_send.status_code == 200, adm_send.text
    assert unreg_send.status_code == 200, unreg_send.text
    assert set(adm_send.json().keys()) == set(unreg_send.json().keys())
    assert adm_send.json()["message"] == unreg_send.json()["message"]
    assert adm_send.json()["success"] is True
    assert "mock_code" not in adm_send.json()
    assert sms_provider.send_count.get(admin_mobile, 0) == adm_sms_before
    assert asyncio.run(redis_service.get(f"otp:{admin_mobile}")) is None

    # 2. Defense-in-depth: even if an OTP exists, /otp/verify must return 403
    auth_service.request_otp(admin_mobile)
    code = auth_service.get_pending_otp(admin_mobile)
    ver_res = client.post("/api/v1/auth/otp/verify", json={"phone": admin_mobile, "code": str(code)})
    assert ver_res.status_code == 403, ver_res.text

    # 3. Direct service-level _verify_otp_tx check
    async def _check_tx():
        async with async_session() as s:
            with pytest.raises(AppException) as exc:
                await auth_service._verify_otp_tx(s, admin_mobile, "123456")
            assert exc.value.status_code == 403
            assert exc.value.code == "ADMIN_OTP_FORBIDDEN"

    asyncio.run(_check_tx())


def test_production_env_and_compose_declare_admin_initial_mobile():
    """Verify .env.production.example and both compose files pass ADMIN_INITIAL_MOBILE & ADMIN_INITIAL_PASSWORD."""
    from pathlib import Path

    env_ex = Path(".env.production.example").read_text(encoding="utf-8")
    assert "ADMIN_INITIAL_MOBILE=" in env_ex
    assert "ADMIN_INITIAL_PASSWORD=" in env_ex

    for compose_file in ("docker-compose.4gb.yml", "docker-compose.prod.yml"):
        text = Path(compose_file).read_text(encoding="utf-8")
        assert "ADMIN_INITIAL_MOBILE" in text, f"Missing ADMIN_INITIAL_MOBILE in {compose_file}"
        assert "ADMIN_INITIAL_PASSWORD" in text, f"Missing ADMIN_INITIAL_PASSWORD in {compose_file}"
        assert "redis:" in text, f"Missing redis service in {compose_file}"
        assert "redis-cli" in text and "ping" in text, f"Missing redis healthcheck in {compose_file}"
        assert "REDIS_URL: redis://redis:6379/0" in text, f"Missing REDIS_URL on backend in {compose_file}"
        assert "condition: service_healthy" in text, f"Missing healthy depends_on in {compose_file}"


def test_production_without_redis_fails_closed_for_otp_and_sessions(client):
    """R6c: In production without Redis, OTP and sessions fail closed (503) and never use per-worker memory."""
    import pytest
    from backend.app.core.redis_client import RedisUnavailableError, ResilientRedisService, redis_service

    # Grab a valid authenticated student token while in dev/test mode
    stu_login = client.post("/api/v1/auth/login", json={"phone": "09123456789", "password": "pass"})
    assert stu_login.status_code == 200, stu_login.text
    stu_token = stu_login.json()["access_token"]

    async def _check_workers():
        w1 = ResilientRedisService()
        w2 = ResilientRedisService()
        w1._is_connected = False
        w1._redis = None
        w1._last_connect_attempt = 1e18
        w2._is_connected = False
        w2._redis = None
        w2._last_connect_attempt = 1e18
        with patch.object(settings, "ENVIRONMENT", "production"):
            for fn in (
                lambda: w1.set("otp:09135550077", "654321", ex=120),
                lambda: w1.get("otp:09135550077"),
                lambda: w1.delete("otp:09135550077"),
                lambda: w1.ttl("otp:09135550077"),
                lambda: w1.atomic_reserve_attempt("otp_attempts:09135550077", 5, 120),
                lambda: w1.acquire_otp_send_slot("09135550077", 60, 10),
                lambda: w2.get("sess:jti-x"),
            ):
                with pytest.raises(RedisUnavailableError) as exc:
                    await fn()
                assert exc.value.status_code == 503
            assert w1._fallback.get("otp:09135550077") is None
            assert w2._fallback.get("sess:jti-x") is None

    asyncio.run(_check_workers())

    # HTTP endpoints in production with unreachable Redis MUST return 503
    orig_conn, orig_red, orig_att = redis_service._is_connected, redis_service._redis, redis_service._last_connect_attempt
    redis_service._is_connected = False
    redis_service._redis = None
    redis_service._last_connect_attempt = 1e18
    try:
        with patch.object(settings, "ENVIRONMENT", "production"):
            p = _unique_phone("0919")
            assert client.post("/api/v1/auth/otp/send", json={"phone": p}).status_code == 503
            assert client.post("/api/v1/auth/otp/verify", json={"phone": p, "code": "123456"}).status_code == 503
            assert client.post(
                "/api/v1/auth/register",
                json={"full_name": "Redis Down", "phone": p, "password": "Password123!"},
            ).status_code == 503
            assert client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {stu_token}"},
            ).status_code == 503
    finally:
        redis_service._is_connected = orig_conn
        redis_service._redis = orig_red
        redis_service._last_connect_attempt = orig_att


def test_otp_attempts_are_atomic_and_not_reset_by_resend_or_sms_failure(client):
    """R6/R6b/R6d: concurrent wrong guesses on Branch A & B allow strictly 5 attempts; resend & SMS failure never reset."""
    import httpx
    from backend.app.core.redis_client import redis_service
    from backend.app.main import app

    async def _run():
        orig_ensure = redis_service._ensure_connection

        async def slow_ensure():
            await asyncio.sleep(0.005)

        redis_service._ensure_connection = slow_ensure
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
                # Branch B race: 60 concurrent wrong guesses
                phone_b = _unique_phone("0913")
                rs = await ac.post("/api/v1/auth/otp/send", json={"phone": phone_b})
                assert rs.status_code == 200, rs.text
                real_b = str(rs.json().get("mock_code") or "")
                wrong_b = [f"{100000 + i}" for i in range(60) if f"{100000 + i}" != real_b][:60]
                resps_b = await asyncio.gather(
                    *[ac.post("/api/v1/auth/otp/verify", json={"phone": phone_b, "code": c}) for c in wrong_b]
                )
                codes_b = {}
                for r in resps_b:
                    codes_b[r.status_code] = codes_b.get(r.status_code, 0) + 1
                assert codes_b.get(401, 0) == settings.OTP_MAX_ATTEMPTS, f"Branch B race leaked guesses: {codes_b}"
                assert codes_b.get(429, 0) == 60 - settings.OTP_MAX_ATTEMPTS, f"Branch B race: {codes_b}"
                assert await redis_service.get(f"otp_attempts:{phone_b}") == str(settings.OTP_MAX_ATTEMPTS)

                # Simulate cooldown elapsed; resend MUST NOT reset attempts
                await redis_service.delete(f"otp_cd:{phone_b}")
                re_b = await ac.post("/api/v1/auth/otp/send", json={"phone": phone_b})
                assert re_b.status_code == 200
                after_re = await ac.post("/api/v1/auth/otp/verify", json={"phone": phone_b, "code": "000000"})
                assert after_re.status_code == 429
                assert await redis_service.get(f"otp_attempts:{phone_b}") == str(settings.OTP_MAX_ATTEMPTS)

                # Branch A race: 60 concurrent wrong guesses on registration_token
                phone_a = _unique_phone("0918")
                r_reg = await ac.post(
                    "/api/v1/auth/register",
                    json={"full_name": "Race Test", "phone": phone_a, "password": "Password123!"},
                )
                assert r_reg.status_code == 200, r_reg.text
                reg_tok = r_reg.json()["registration_token"]
                real_a = str(r_reg.json().get("mock_code") or "")
                wrong_a = [f"{100000 + i}" for i in range(60) if f"{100000 + i}" != real_a][:60]
                resps_a = await asyncio.gather(
                    *[
                        ac.post(
                            "/api/v1/auth/otp/verify",
                            json={"phone": phone_a, "code": c, "registration_token": reg_tok},
                        )
                        for c in wrong_a
                    ]
                )
                codes_a = {}
                for r in resps_a:
                    codes_a[r.status_code] = codes_a.get(r.status_code, 0) + 1
                assert codes_a.get(401, 0) == settings.OTP_MAX_ATTEMPTS, f"Branch A race leaked guesses: {codes_a}"
                assert codes_a.get(429, 0) == 60 - settings.OTP_MAX_ATTEMPTS, f"Branch A race: {codes_a}"
                assert await redis_service.get(f"pending_reg_attempts:{reg_tok}") == str(settings.OTP_MAX_ATTEMPTS)

                # R6d: SMS dispatch failure deletes OTP and keeps attempt counter intact
                orig_sms = sms_provider.send_otp_sms

                async def fail_sms(_p, _c):
                    return {"dispatched": False, "provider": "smsir"}

                sms_provider.send_otp_sms = fail_sms
                try:
                    await redis_service.delete(f"otp_cd:{phone_b}")
                    r_fail = await ac.post("/api/v1/auth/otp/send", json={"phone": phone_b})
                    assert r_fail.status_code == 503
                    assert await redis_service.get(f"otp:{phone_b}") is None
                    assert await redis_service.get(f"otp_attempts:{phone_b}") == str(settings.OTP_MAX_ATTEMPTS)
                finally:
                    sms_provider.send_otp_sms = orig_sms
        finally:
            redis_service._ensure_connection = orig_ensure

    asyncio.run(_run())


def test_per_phone_otp_cooldown_and_daily_cap_shared_across_register_and_send(client):
    """R6b: /register and /otp/send share atomic IP-independent cooldown and daily cap per phone."""
    bomb_phone = _unique_phone("0912")
    before = sms_provider.send_count.get(bomb_phone, 0)

    # 1. /register consumes slot #1; immediate /otp/send from a DIFFERENT IP must be 429
    r1 = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.0.1"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r1.status_code == 200, r1.text
    r_cd_send = client.post(
        "/api/v1/auth/otp/send",
        headers={"X-Real-IP": "10.0.0.2"},
        json={"phone": bomb_phone},
    )
    assert r_cd_send.status_code == 429, f"Expected cooldown 429 across /register->/otp/send, got {r_cd_send.status_code}"

    # 2. Immediate /register from another IP also returns 429
    r_cd_reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.0.3"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r_cd_reg.status_code == 429

    # 3. Exhaust remaining daily quota across alternating /otp/send and /register (different IPs)
    from backend.app.core.redis_client import redis_service
    limit = settings.OTP_DAILY_LIMIT_PER_PHONE
    for idx in range(2, limit + 1):
        asyncio.run(redis_service.delete(f"otp_cd:{bomb_phone}"))
        hdrs = {"X-Real-IP": f"10.0.1.{idx}"}
        if idx % 2 == 0:
            rx = client.post("/api/v1/auth/otp/send", headers=hdrs, json={"phone": bomb_phone})
        else:
            rx = client.post(
                "/api/v1/auth/register",
                headers=hdrs,
                json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
            )
        assert rx.status_code == 200, f"Slot {idx}/{limit} failed: {rx.status_code} {rx.text}"

    # 4. Next attempt AFTER cooldown expires must STILL be rejected with 429 (daily cap reached)
    asyncio.run(redis_service.delete(f"otp_cd:{bomb_phone}"))
    r_cap_send = client.post("/api/v1/auth/otp/send", headers={"X-Real-IP": "10.0.2.1"}, json={"phone": bomb_phone})
    r_cap_reg = client.post(
        "/api/v1/auth/register",
        headers={"X-Real-IP": "10.0.2.2"},
        json={"full_name": "Spam Test", "phone": bomb_phone, "password": "Password123!"},
    )
    assert r_cap_send.status_code == 429, r_cap_send.text
    assert r_cap_reg.status_code == 429, r_cap_reg.text
    assert sms_provider.send_count.get(bomb_phone, 0) - before == limit
