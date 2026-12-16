"""Transactional email delivery service powered by Resend."""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger("foodlence.email")

RESEND_API_URL = "https://api.resend.com/emails"


def send_password_reset_otp(
    *,
    to_email: str,
    display_name: str,
    otp: str,
    expire_minutes: int = 10,
) -> None:
    """Send a 6-digit password reset OTP email via Resend REST API."""
    api_key = (settings.RESEND_API_KEY or "").strip()
    from_email = (settings.EMAIL_FROM or "").strip() or "noreply@jillzgems.com"

    if not api_key:
        if settings.is_production:
            raise ServiceUnavailableError(
                message="Password reset email is unavailable.",
                code="EMAIL_SERVICE_UNAVAILABLE",
            )
        logger.warning(
            "RESEND_API_KEY is not configured. Skipping email delivery. "
            "DEV OTP for %s is: %s",
            to_email,
            otp,
        )
        return

    safe_name = display_name.strip() or "there"
    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 480px; margin: 0 auto; padding: 24px; background: #ffffff; border: 1px solid #e5e7eb; border-radius: 16px;">
      <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 20px;">
        <div style="width: 36px; height: 36px; background: #16A085; border-radius: 10px; color: #ffffff; font-weight: bold; font-size: 18px; line-height: 36px; text-align: center;">F</div>
        <span style="font-size: 20px; font-weight: 700; color: #111827;">FoodLense</span>
      </div>
      <h2 style="margin: 0 0 8px; color: #111827; font-size: 20px;">Reset your password</h2>
      <p style="margin: 0 0 20px; color: #4b5563; font-size: 14px; line-height: 1.5;">
        Hi {safe_name}, we received a request to reset your FoodLense password.
        Enter the verification code below in the app to continue:
      </p>
      <div style="background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 12px; padding: 18px; text-align: center; margin-bottom: 20px;">
        <span style="font-size: 32px; font-weight: 800; letter-spacing: 8px; color: #0f766e;">{otp}</span>
      </div>
      <p style="margin: 0 0 8px; color: #6b7280; font-size: 13px;">
        This code expires in <strong>{expire_minutes} minutes</strong>.
      </p>
      <p style="margin: 0; color: #9ca3af; font-size: 12px;">
        If you didn't request a password reset, you can safely ignore this email.
      </p>
    </div>
    """

    text_body = (
        f"Hi {safe_name},\n\n"
        f"Your FoodLense password reset code is: {otp}\n\n"
        f"This code expires in {expire_minutes} minutes.\n"
        f"If you did not request this, you can safely ignore this email."
    )

    payload = {
        "from": f"FoodLense <{from_email}>",
        "to": [to_email],
        "subject": f"{otp} is your FoodLense password reset code",
        "html": html_body,
        "text": text_body,
    }

    try:
        response = httpx.post(
            RESEND_API_URL,
            json=payload,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=15.0,
        )
        if response.status_code >= 400:
            logger.error(
                "Resend rejected a password reset email with status %s",
                response.status_code,
            )
            raise ServiceUnavailableError(
                message="Could not send verification email right now. Please try again shortly.",
                code="EMAIL_DELIVERY_FAILED",
            )
        logger.info("Password reset OTP email dispatched via Resend to %s", to_email)
    except ServiceUnavailableError:
        raise
    except Exception as exc:
        logger.exception("Unexpected error calling Resend API for %s: %s", to_email, exc)
        raise ServiceUnavailableError(
            message="Could not connect to email service. Please try again shortly.",
            code="EMAIL_SERVICE_UNAVAILABLE",
        ) from exc
