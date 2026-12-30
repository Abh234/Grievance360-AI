"""Secure WhatsApp media retrieval, validation, storage, and audio transcription."""

import secrets
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations.whatsapp.client import whatsapp_client
from app.llm.gemini_client import gemini_client
from app.models import Attachment, WhatsAppMedia

ALLOWED_IMAGE_DOC_MIME = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}
ALLOWED_AUDIO_MIME = {
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/wav": ".wav",
    "audio/webm": ".webm",
}
MAX_MEDIA_BYTES = 10 * 1024 * 1024


def process_whatsapp_media(
    db: Session,
    *,
    meta_media_id: str,
    message_id: str | None = None,
    grievance_id: str | None = None,
    filename: str = "",
    mime_type: str = "",
    is_audio: bool = False,
    language_hint: str = "en",
    raw_bytes_override: bytes | None = None,
) -> dict:
    """Download, validate, and store WhatsApp media; transcribe if audio."""
    if raw_bytes_override is not None:
        content = raw_bytes_override
        detected_mime = mime_type or ("audio/ogg" if is_audio else "image/jpeg")
    else:
        content, detected_mime, err = whatsapp_client.download_media(media_id=meta_media_id)
        if content is None:
            return {"ok": False, "error": err or "Could not download media.", "transcript": ""}

    if len(content) == 0 or len(content) > MAX_MEDIA_BYTES:
        return {"ok": False, "error": "Media exceeds 10 MB limit or is empty.", "transcript": ""}

    base_mime = detected_mime.split(";")[0].strip().lower()
    allowed_map = ALLOWED_AUDIO_MIME if is_audio else ALLOWED_IMAGE_DOC_MIME
    if base_mime not in allowed_map:
        return {"ok": False, "error": f"Unsupported media type: {base_mime}", "transcript": ""}

    ext = allowed_map[base_mime]
    safe_name = Path(filename or f"wa_{meta_media_id[:8]}{ext}").name
    if not safe_name.lower().endswith(ext):
        safe_name = f"{safe_name}{ext}"

    storage_dir = Path(settings.upload_dir) / "whatsapp"
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_key = f"whatsapp/{secrets.token_hex(16)}{ext}"
    (Path(settings.upload_dir) / storage_key).write_bytes(content)

    wa_media = WhatsAppMedia(
        grievance_id=grievance_id,
        message_id=message_id,
        meta_media_id=meta_media_id,
        filename=safe_name[:200],
        mime_type=base_mime,
        size_bytes=len(content),
        storage_key=storage_key,
    )
    db.add(wa_media)

    if grievance_id and not is_audio:
        db.add(
            Attachment(
                grievance_id=grievance_id,
                filename=safe_name[:200],
                content_type=base_mime,
                size_bytes=len(content),
                storage_key=storage_key,
                kind="whatsapp_evidence",
            )
        )

    transcript = ""
    if is_audio:
        text, _, _ = gemini_client.transcribe_audio(
            audio_bytes=content,
            mime_type=base_mime,
            language_hint=language_hint,
        )
        transcript = text or ""

    db.flush()
    return {
        "ok": True,
        "media_id": wa_media.id,
        "filename": wa_media.filename,
        "mime_type": base_mime,
        "size_bytes": len(content),
        "storage_key": storage_key,
        "transcript": transcript,
    }
