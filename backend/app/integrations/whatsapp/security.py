"""Webhook signature validation (HMAC SHA-256) and verification token checks."""

import hashlib
import hmac
import re

from app.core.config import settings


def verify_meta_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Validate X-Hub-Signature-256 ('sha256=<hex>') against META_APP_SECRET."""
    secret = settings.meta_app_secret.strip()
    if not secret:
        # When META_APP_SECRET is not configured, allow only if explicit header is absent in dev/simulator
        return not bool(signature_header)
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def verify_webhook_token(token: str | None) -> bool:
    configured = settings.whatsapp_verify_token.strip()
    if not configured:
        return False
    return hmac.compare_digest(configured, (token or "").strip())


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) < 4:
        return "***"
    return f"***{digits[-4:]}"
