"""Agent 2: Classification Agent grounded strictly in grievance_category_master.csv."""

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.gemini_client import gemini_client, sanitize_untrusted_text
from app.models import GrievanceCategory
from app.orchestration.state import ClassificationOutput

CATEGORY_KEYWORDS = [
    ("C017", ("women safety", "harassment", "eve teasing", "stalking", "महिला सुरक्षा", "छळ", "छेड़छाड़")),
    ("C018", ("child safety", "child protection", "child labour", "minor", "बाल संरक्षण", "मुलांची सुरक्षा")),
    ("C026", ("threat", "public safety", "violence", "attack", "assault", "धमकी", "सुरक्षा धोका", "खतरा")),
    ("C010", ("exposed wire", "electrical hazard", "live wire", "shock", "short circuit", "खुली तार", "वीज धोका")),
    ("C030", ("confidential medical", "medical privacy", "hiv", "mental health", "गोपनीय आरोग्य")),
    ("C003", ("pipeline", "pipe leak", "tap leak", "water leak", "पाणी गळती", "नल लीक", "पाइपलाइन")),
    ("C005", ("water quality", "dirty water", "contaminated water", "smelly water", "अस्वच्छ पाणी", "गंदा पानी")),
    ("C004", ("irregular water", "no water", "water supply", "water shortage", "पाणीपुरवठा", "पाणी येत नाही", "पानी नहीं")),
    ("C001", ("pothole", "damaged road", "broken road", "road repair", "खड्डे", "रस्ता खराब", "सड़क खराब")),
    ("C002", ("footpath", "sidewalk", "pavement", "पदपथ", "फुटपाथ")),
    ("C008", ("blocked drain", "drainage", "sewer", "waterlogging", "नाली बंद", "गटार", "नाला")),
    ("C006", ("garbage", "waste collection", "trash", "dustbin", "कचरा उचल", "कचरा")),
    ("C007", ("open dumping", "litter", "illegal dumping", "उघड्यावर कचरा")),
    ("C009", ("streetlight", "street light", "lamp post", "power outage", "electricity", "light", "वीज", "बिजली", "स्ट्रीट लाइट")),
    ("C012", ("unsafe public sanitation", "dirty toilet", "public toilet", "अस्वच्छ शौचालय")),
    ("C011", ("hospital", "health centre", "clinic", "medicine", "doctor", "आरोग्य", "अस्पताल")),
    ("C013", ("certificate", "income certificate", "caste certificate", "record delay", "दाखला", "प्रमाणपत्र")),
    ("C014", ("land record", "7/12", "satbara", "mutation", "सातबारा", "जमीन नोंद", "खसरा")),
    ("C015", ("gram panchayat", "panchayat", "sarpanch", "ग्रामपंचायत", "पंचायत")),
    ("C016", ("park", "garden", "playground", "public space", "उद्यान", "बगीचा")),
    ("C019", ("welfare scheme", "pension", "scholarship", "subsidy", "निवृत्ती", "पेंशन", "योजना")),
    ("C020", ("school", "teacher", "classroom", "education", "शाळा", "विद्यालय", "स्कूल")),
    ("C021", ("bus stop", "bus", "transport", "auto", "बस", "वाहतूक", "परिवहन")),
    ("C022", ("agricultural", "farming", "crop", "seed", "fertilizer", "शेती", "पीक", "कृषि")),
    ("C023", ("irrigation", "canal", "dam", "पाटबंधारे", "कालवा", "सिंचाई", "नहर")),
    ("C024", ("veterinary", "cattle", "livestock", "animal", "पशुवैद्यकीय", "जनावर", "पशु")),
    ("C025", ("ration", "pds", "fair price shop", "रेशन", "राशन")),
    ("C027", ("flood", "storm", "cyclone", "landslide", "पूर", "वादळ", "बाढ़", "तूफान")),
    ("C028", ("wrong department", "misrouted", "चुकीचा विभाग")),
    ("C029", ("repeated", "unresolved", "reopen", "पुन्हा पुन्हा", "सुटले नाही")),
]


class _LlmClassSchema(BaseModel):
    category_code: str = Field(description="Exact code from C001..C030 or UNKNOWN")
    priority: str = Field(description="Low, Medium, High, or Critical")
    sentiment: str = Field(description="Calm, Concerned, Urgent, or Distressed")
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str


def _keyword_classify(text: str) -> tuple[str, float, str]:
    lowered = (text or "").lower()
    for code, words in CATEGORY_KEYWORDS:
        if any(word in lowered or word in (text or "") for word in words):
            return code, 0.86, f"Matched complaint text to official category {code} from grievance_category_master.csv."
    return "", 0.42, "No confident category match. A human reviewer should confirm the category."


def run_classification_agent(
    db: Session,
    *,
    text: str,
    requested_category_id: str | None = None,
    requested_priority: str = "Medium",
) -> ClassificationOutput:
    safe_text = sanitize_untrusted_text(text)
    categories = db.scalars(select(GrievanceCategory).where(GrievanceCategory.is_active.is_(True))).all()
    by_code = {c.code: c for c in categories}

    # Explicit citizen selection takes priority over automated guessing
    if requested_category_id:
        chosen = db.get(GrievanceCategory, requested_category_id)
        if chosen:
            dept = chosen.department
            return ClassificationOutput(
                category_id=chosen.id,
                category_code=chosen.code,
                category_name=chosen.name,
                subcategory=chosen.subcategory,
                department_id=dept.id if dept else None,
                department_code=dept.code if dept else None,
                department_name=dept.name if dept else None,
                priority="High" if chosen.is_sensitive else requested_priority,
                sentiment="Urgent" if chosen.is_sensitive else "Concerned",
                confidence=0.95,
                explanation=f"Citizen selected official category {chosen.code} ({chosen.subcategory}).",
                used_llm=False,
                model_name="citizen-selected",
            )

    code, confidence, explanation = _keyword_classify(safe_text)
    sentiment = "Urgent" if any(w in safe_text.lower() for w in ("urgent", "danger", "hazard", "threat", "harassment")) else "Concerned"
    used_llm = False
    model_name = "deterministic-classifier"
    token_usage = 0
    priority = requested_priority

    # Attempt Gemini classification grounded strictly on master sheet codes
    if by_code:
        catalog_lines = "\n".join(f"{c.code}: {c.name} -> {c.subcategory}" for c in categories)
        llm_parsed, llm_meta = gemini_client.generate_structured(
            system_instruction=(
                "You are the Classification Agent. Choose ONLY one exact category_code from the master list below. "
                "Never invent codes or departments. If uncertain, set confidence < 0.70.\n\n"
                f"{catalog_lines}"
            ),
            user_content=f"Classify complaint: {safe_text}",
            schema=_LlmClassSchema,
        )
        if llm_parsed is not None and llm_parsed.category_code in by_code:
            code = llm_parsed.category_code
            confidence = float(llm_parsed.confidence)
            explanation = llm_parsed.explanation
            priority = llm_parsed.priority
            sentiment = llm_parsed.sentiment
            used_llm = llm_meta.used_llm
            model_name = llm_meta.model
            token_usage = llm_meta.token_usage

    category = by_code.get(code)
    department = category.department if category and category.department else None
    if category and category.is_sensitive:
        priority = "High"

    return ClassificationOutput(
        category_id=category.id if category else None,
        category_code=category.code if category else None,
        category_name=category.name if category else None,
        subcategory=category.subcategory if category else None,
        department_id=department.id if department else None,
        department_code=department.code if department else None,
        department_name=department.name if department else None,
        priority=priority,
        sentiment=sentiment,
        confidence=round(confidence, 3),
        explanation=explanation,
        used_llm=used_llm,
        model_name=model_name,
        token_usage=token_usage,
    )
