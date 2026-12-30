"""Official Meta WhatsApp Business Platform Cloud API HTTP client."""

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("grievance360.whatsapp")


class MetaWhatsAppClient:
    """Thin, configurable Graph API client with graceful unconfigured fallback."""

    def _base_url(self) -> str:
        ver = (settings.whatsapp_api_version or "v21.0").strip()
        return f"https://graph.facebook.com/{ver}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {settings.whatsapp_access_token.strip()}",
            "Content-Type": "application/json",
        }

    def is_ready(self) -> bool:
        return bool(settings.whatsapp_enabled and settings.whatsapp_configured)

    def send_text(self, *, to_phone: str, body: str) -> dict[str, Any]:
        if not self.is_ready():
            return {"status": "UNCONFIGURED", "message_id": None, "detail": "WhatsApp Cloud API credentials not active."}
        url = f"{self._base_url()}/{settings.whatsapp_phone_number_id.strip()}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone.lstrip("+"),
            "type": "text",
            "text": {"preview_url": False, "body": body[:4096]},
        }
        try:
            res = httpx.post(url, headers=self._headers(), json=payload, timeout=8.0)
            data = res.json() if res.content else {}
            if 200 <= res.status_code < 300:
                msg_id = (data.get("messages") or [{}])[0].get("id")
                return {"status": "SENT", "message_id": msg_id, "detail": ""}
            logger.warning("Meta WhatsApp send_text failed (%s)", res.status_code)
            return {"status": "FAILED", "message_id": None, "detail": f"HTTP {res.status_code}"}
        except Exception as exc:
            logger.warning("Meta WhatsApp send_text exception: %s", exc)
            return {"status": "FAILED", "message_id": None, "detail": str(exc)[:200]}

    def send_template(
        self,
        *,
        to_phone: str,
        template_name: str,
        language_code: str = "en",
        params: list[str] | None = None,
    ) -> dict[str, Any]:
        if not self.is_ready():
            return {"status": "UNCONFIGURED", "message_id": None, "detail": "WhatsApp Cloud API credentials not active."}
        url = f"{self._base_url()}/{settings.whatsapp_phone_number_id.strip()}/messages"
        components = []
        if params:
            components.append(
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)[:256]} for p in params],
                }
            )
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "to": to_phone.lstrip("+"),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
            },
        }
        if components:
            payload["template"]["components"] = components
        try:
            res = httpx.post(url, headers=self._headers(), json=payload, timeout=8.0)
            data = res.json() if res.content else {}
            if 200 <= res.status_code < 300:
                msg_id = (data.get("messages") or [{}])[0].get("id")
                return {"status": "SENT", "message_id": msg_id, "detail": ""}
            return {"status": "FAILED", "message_id": None, "detail": f"HTTP {res.status_code}"}
        except Exception as exc:
            return {"status": "FAILED", "message_id": None, "detail": str(exc)[:200]}

    def download_media(self, *, media_id: str) -> tuple[bytes | None, str, str | None]:
        """Fetch media URL from Graph API and download bytes securely."""
        if not settings.whatsapp_access_token.strip():
            return None, "application/octet-stream", "WHATSAPP_ACCESS_TOKEN not configured."
        meta_url = f"{self._base_url()}/{media_id}"
        try:
            info = httpx.get(meta_url, headers={"Authorization": f"Bearer {settings.whatsapp_access_token.strip()}"}, timeout=8.0)
            if info.status_code != 200:
                return None, "application/octet-stream", f"Media lookup failed ({info.status_code})."
            info_json = info.json()
            dl_url = info_json.get("url")
            mime = info_json.get("mime_type") or "application/octet-stream"
            if not dl_url:
                return None, mime, "Media download URL missing."
            file_res = httpx.get(dl_url, headers={"Authorization": f"Bearer {settings.whatsapp_access_token.strip()}"}, timeout=15.0)
            if file_res.status_code != 200:
                return None, mime, f"Media download failed ({file_res.status_code})."
            return file_res.content, mime, None
        except Exception as exc:
            return None, "application/octet-stream", str(exc)[:200]


whatsapp_client = MetaWhatsAppClient()
