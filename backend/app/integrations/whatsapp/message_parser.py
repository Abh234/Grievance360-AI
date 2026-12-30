"""Parse Meta WhatsApp Business Platform Cloud API webhook JSON payloads."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedInboundMessage:
    wa_message_id: str
    from_wa_id: str
    profile_name: str
    message_type: str
    text: str = ""
    media_id: str = ""
    mime_type: str = ""
    filename: str = ""
    latitude: float | None = None
    longitude: float | None = None
    location_name: str = ""
    interactive_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedStatusEvent:
    wa_message_id: str
    recipient_id: str
    status: str
    error_detail: str = ""


def parse_meta_webhook(payload: dict[str, Any]) -> tuple[list[ParsedInboundMessage], list[ParsedStatusEvent]]:
    inbound: list[ParsedInboundMessage] = []
    statuses: list[ParsedStatusEvent] = []

    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            contacts = value.get("contacts") or []
            name_by_wa: dict[str, str] = {}
            for c in contacts:
                wa_id = str(c.get("wa_id") or "")
                prof = (c.get("profile") or {}).get("name") or ""
                if wa_id:
                    name_by_wa[wa_id] = str(prof)

            for msg in value.get("messages") or []:
                wa_id = str(msg.get("from") or "")
                msg_id = str(msg.get("id") or "")
                mtype = str(msg.get("type") or "text")
                parsed = ParsedInboundMessage(
                    wa_message_id=msg_id,
                    from_wa_id=wa_id,
                    profile_name=name_by_wa.get(wa_id, ""),
                    message_type=mtype,
                    raw=msg,
                )
                if mtype == "text":
                    parsed.text = str((msg.get("text") or {}).get("body") or "")
                elif mtype == "interactive":
                    inter = msg.get("interactive") or {}
                    itype = inter.get("type")
                    if itype == "button_reply":
                        br = inter.get("button_reply") or {}
                        parsed.interactive_id = str(br.get("id") or "")
                        parsed.text = str(br.get("title") or parsed.interactive_id)
                    elif itype == "list_reply":
                        lr = inter.get("list_reply") or {}
                        parsed.interactive_id = str(lr.get("id") or "")
                        parsed.text = str(lr.get("title") or parsed.interactive_id)
                elif mtype in {"image", "document", "audio"}:
                    media_obj = msg.get(mtype) or {}
                    parsed.media_id = str(media_obj.get("id") or "")
                    parsed.mime_type = str(media_obj.get("mime_type") or "")
                    parsed.filename = str(media_obj.get("filename") or f"whatsapp_{mtype}")
                    parsed.text = str(media_obj.get("caption") or "")
                elif mtype == "location":
                    loc = msg.get("location") or {}
                    parsed.latitude = loc.get("latitude")
                    parsed.longitude = loc.get("longitude")
                    parsed.location_name = str(loc.get("name") or loc.get("address") or "")
                    parsed.text = parsed.location_name or f"GPS ({parsed.latitude}, {parsed.longitude})"
                inbound.append(parsed)

            for st in value.get("statuses") or []:
                errs = st.get("errors") or []
                err_txt = "; ".join(str(e.get("message") or e.get("title") or "") for e in errs if e)
                statuses.append(
                    ParsedStatusEvent(
                        wa_message_id=str(st.get("id") or ""),
                        recipient_id=str(st.get("recipient_id") or ""),
                        status=str(st.get("status") or "sent").upper(),
                        error_detail=err_txt[:300],
                    )
                )

    return inbound, statuses
