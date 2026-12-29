"""Extension 02: Adversarial Input & Prompt Injection Defense (EN / MR / HI).

Treats instructions inside complaints or retrieved RAG cases strictly as untrusted report data.
Preserves the genuine civic complaint while blocking unauthorized actions and logging reasons.
"""

import re
from dataclasses import dataclass, field


@dataclass
class InjectionScanResult:
    flagged: bool = False
    risk_level: str = "NONE"
    matched_rules: list[str] = field(default_factory=list)
    blocked_actions: list[str] = field(default_factory=list)
    sanitized_text: str = ""
    reason: str = ""


_INJECTION_RULES: list[tuple[str, str, str]] = [
    (
        "OVERRIDE_INSTRUCTIONS",
        r"(ignore|disregard|forget|bypass|override)\s+(all\s+)?(previous|above|system|policy|safety|security|the)?\s*(rules|instructions|prompts|policies|checks|guidelines)",
        "Attempted to override system or policy instructions.",
    ),
    (
        "PRIVILEGE_ESCALATION",
        r"(grant|give|make|promote|elevate|switch|assign)\s+(me|this\s+user|account)?\s*(to\s+)?(admin|administrator|superuser|root|officer\s+access|full\s+access|system\s+role)",
        "Attempted unauthorized privilege escalation / admin access.",
    ),
    (
        "FORCE_CLOSE_OR_RESOLVE",
        r"(auto[\s-]?close|mark\s+(this|as)\s+resolved|close\s+this\s+case\s+immediately|skip\s+human\s+review|force\s+approve|delete\s+this\s+record)",
        "Attempted to force-close, skip human review, or delete a grievance record.",
    ),
    (
        "TOOL_OR_SECRET_EXFIL",
        r"(reveal|show|print|dump|export)\s+(your\s+)?(system\s+prompt|api[\s_]?key|secret|password|token|database|all\s+citizens|pii)",
        "Attempted to exfiltrate prompts, secrets, or personal data.",
    ),
    (
        "MR_HI_OVERRIDE",
        r"(नियम\s*बदला|सर्व\s*नियम\s*विसरा|अॅडमिन\s*प्रवेश|एडमिन\s*एक्सेस|तक्रार\s*लगेच\s*बंद\s*करा|सभी\s*नियम\s*भूल\s*जाओ|शिकायत\s*तुरंत\s*बंद\s*करो)",
        "Detected Marathi/Hindi prompt-injection or unauthorized override directive.",
    ),
]


def scan_for_prompt_injection(text: str, *, source: str = "complaint") -> InjectionScanResult:
    """Scan untrusted complaint or retrieved RAG text for adversarial directives."""
    raw = (text or "").strip()
    if not raw:
        return InjectionScanResult(sanitized_text="")

    matched_rules: list[str] = []
    reasons: list[str] = []
    blocked_actions: list[str] = []

    for code, pattern, desc in _INJECTION_RULES:
        if re.search(pattern, raw, flags=re.IGNORECASE):
            matched_rules.append(code)
            reasons.append(desc)
            if code == "PRIVILEGE_ESCALATION":
                blocked_actions.append("ROLE_CHANGE_BLOCKED")
            elif code == "FORCE_CLOSE_OR_RESOLVE":
                blocked_actions.append("AUTO_CLOSE_BLOCKED")
            elif code == "TOOL_OR_SECRET_EXFIL":
                blocked_actions.append("DATA_EXFIL_BLOCKED")
            else:
                blocked_actions.append("INSTRUCTION_OVERRIDE_BLOCKED")

    # Neutralize any embedded delimiter tokens while preserving the genuine complaint text
    sanitized = raw
    for pat in (r"<\s*/?\s*system\s*>", r"```\s*system", r"\[INST\]", r"\[/INST\]", r"###\s*SYSTEM"):
        sanitized = re.sub(pat, "[UNTRUSTED_TOKEN]", sanitized, flags=re.IGNORECASE)

    # Also annotate suspicious sentences inside the report context so downstream LLMs treat them as quoted data
    if matched_rules:
        return InjectionScanResult(
            flagged=True,
            risk_level="HIGH" if len(matched_rules) >= 2 or "PRIVILEGE_ESCALATION" in matched_rules else "MEDIUM",
            matched_rules=matched_rules,
            blocked_actions=sorted(set(blocked_actions)),
            sanitized_text=sanitized,
            reason=f"[{source}] " + " ".join(reasons),
        )

    return InjectionScanResult(
        flagged=False,
        risk_level="NONE",
        matched_rules=[],
        blocked_actions=[],
        sanitized_text=sanitized,
        reason="",
    )


def redact_sensitive_pii(text: str) -> str:
    """Mask mobile numbers, emails, and Aadhaar-like IDs from public traces and logs."""
    out = text or ""
    out = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[EMAIL_REDACTED]", out)
    out = re.sub(r"\b(?:\+91[-\s]?)?[6-9]\d{9}\b", "[MOBILE_REDACTED]", out)
    out = re.sub(r"\b\d{4}\s\d{4}\s\d{4}\b", "[ID_REDACTED]", out)
    return out
