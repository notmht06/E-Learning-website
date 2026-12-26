# -*- coding: utf-8 -*-
"""Shared test helpers for the two-step OTP-verified registration flow."""
from backend.app.core.sms_provider import sms_provider


def register_and_verify_student(
    client,
    full_name: str,
    phone: str,
    password: str,
):
    """
    Completes the secure two-step registration flow:
    1) POST /api/v1/auth/register -> asserts otp_required=True and NO access_token/user created yet.
    2) POST /api/v1/auth/otp/verify with registration_token + OTP -> returns final Response.
    """
    init_res = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "phone": phone, "password": password},
    )
    if init_res.status_code != 200:
        return init_res

    init_data = init_res.json()
    assert init_data.get("otp_required") is True, f"Expected otp_required=True, got: {init_data}"
    assert "access_token" not in init_data, f"Registration must not issue access_token before OTP: {init_data}"
    reg_token = init_data.get("registration_token")
    assert reg_token, f"Expected registration_token in response: {init_data}"

    code = init_data.get("mock_code") or sms_provider.last_sent.get(init_data.get("phone", phone))
    assert code, f"Expected OTP code for {phone} from mock_code or sms_provider"

    return client.post(
        "/api/v1/auth/otp/verify",
        json={
            "phone": phone,
            "code": str(code),
            "registration_token": reg_token,
        },
    )
