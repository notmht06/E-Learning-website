# -*- coding: utf-8 -*-
"""Wave 1 S-15 regression test: changing password must revoke all active sessions in DB and Redis."""
import uuid
from backend.app.services.auth_service import auth_service


def test_password_change_revokes_all_active_sessions(client):
    import asyncio
    from backend.app.models.database import async_session
    from backend.app.models.models import User
    from backend.app.core.security import hash_password

    phone = f"0915{uuid.uuid4().int % 10_000_000:07d}"
    old_pw = "OldStrongPass!123"
    new_pw = "NewStrongPass!456"

    async def _seed_user():
        async with async_session() as db:
            u = User(
                id=f"usr-s15-{uuid.uuid4().hex[:8]}",
                mobile=phone,
                full_name="کاربر آزمون رمز",
                role="student",
                is_active=True,
                hashed_password=hash_password(old_pw),
            )
            db.add(u)
            await db.commit()

    asyncio.run(_seed_user())

    login1 = client.post("/api/v1/auth/login", json={"phone": phone, "password": old_pw})
    assert login1.status_code == 200
    tok1 = login1.json()["access_token"]

    login2 = client.post("/api/v1/auth/login", json={"phone": phone, "password": old_pw})
    assert login2.status_code == 200
    tok2 = login2.json()["access_token"]

    # Both sessions work initially
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok1}"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 200

    # Change password from session 1
    upd = client.put(
        "/api/v1/auth/profile",
        json={"current_password": old_pw, "password": new_pw},
        headers={"Authorization": f"Bearer {tok1}"},
    )
    assert upd.status_code == 200, upd.text

    # BOTH old sessions must immediately return 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok1}"}).status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok2}"}).status_code == 401

    # Login with new password succeeds
    login3 = client.post("/api/v1/auth/login", json={"phone": phone, "password": new_pw})
    assert login3.status_code == 200
    tok3 = login3.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok3}"}).status_code == 200
