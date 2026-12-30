"""Official HackFusion 4.0 Live Policy & Schema Pack Loader (V2, V3, V4).

Loads real CSV packs from C:\\abhay\\V2, V3, V4 (relative to workspace parent):
  - department_directory.csv  (D001–D028)
  - grievance_category_master.csv (V2: 40 cats + required_fields; V3: 50 cats + evidence_mode; V4: 60 cats + escalation_hours)
  - fields.csv                (dynamic field definitions with types & constraints)
  - local_rules.csv           (taluka-specific department / SLA / require_review overrides)
  - policy_cases.csv          (8,000 NEW/OPEN evaluation cases per version)

Strict guarantees:
  - Enforces ordered application: V1 -> V2 -> V3 -> V4
  - Invalid packs are rejected with explanation while keeping previous version active
  - Re-applying an already applied version is idempotent (no duplicate work orders)
  - Sensitive / identity_hiding categories NEVER allow auto-resolution
"""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    AuditLog,
    Department,
    DynamicFieldDef,
    Grievance,
    GrievanceCategory,
    LocalRule,
    PolicySchemaVersion,
    User,
)
from app.services.extensions import ensure_work_order

REPO_ROOT = Path(__file__).resolve().parents[3]
REPO_POLICY_PACKS_DIR = REPO_ROOT / "data" / "policy_packs"
WORKSPACE_PARENT = Path(__file__).resolve().parents[4]  # fallback parent folder
REQUIRED_PACK_FILES = (
    "department_directory.csv",
    "grievance_category_master.csv",
    "fields.csv",
    "local_rules.csv",
    "policy_cases.csv",
)
VALID_FIELD_TYPES = {"text", "integer", "boolean", "enum"}


def _to_bool(val: str | None) -> bool:
    return str(val or "").strip().lower() in {"true", "1", "yes", "y"}


def _read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        rows = [{k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in row.items() if k} for row in reader]
    return headers, rows


def _pack_dir(version_label: str) -> Path:
    ver = version_label.strip().upper()
    repo_dir = REPO_POLICY_PACKS_DIR / ver
    if repo_dir.exists() and repo_dir.is_dir():
        return repo_dir
    return WORKSPACE_PARENT / ver


def inspect_available_packs(db: Session) -> list[dict[str, Any]]:
    """Return metadata & counts for all official V2/V3/V4 folders on disk."""
    applied_map = {
        r.version_label: r.status
        for r in db.scalars(select(PolicySchemaVersion)).all()
    }
    packs: list[dict[str, Any]] = []
    for ver in ("V2", "V3", "V4"):
        d = _pack_dir(ver)
        exists = d.exists() and d.is_dir()
        files_present = [f for f in REQUIRED_PACK_FILES if exists and (d / f).exists()]
        counts: dict[str, int] = {}
        if exists:
            for fname in REQUIRED_PACK_FILES:
                fp = d / fname
                if fp.exists():
                    with fp.open("r", encoding="utf-8-sig") as fh:
                        counts[fname] = max(0, sum(1 for _ in fh) - 1)
        packs.append(
            {
                "version_label": ver,
                "version_number": int(ver[1:]),
                "path": str(d),
                "available": len(files_present) == len(REQUIRED_PACK_FILES),
                "files_present": files_present,
                "counts": counts,
                "status": applied_map.get(ver, "PENDING"),
            }
        )
    return packs


def validate_field_answer(field_def: dict[str, Any], value: Any) -> tuple[bool, str]:
    """Validate a single answer against fields.csv type & constraint."""
    ftype = (field_def.get("type") or field_def.get("field_type") or "text").strip().lower()
    constraint = (field_def.get("constraint") or field_def.get("constraint_expr") or "").strip()
    fid = field_def.get("field_id", "")

    if value is None or (isinstance(value, str) and value.strip() == ""):
        return False, f"Missing required field '{fid}'."

    if ftype == "text":
        return (True, "") if isinstance(value, str) and value.strip() else (False, f"Field '{fid}' must be non-empty text.")

    if ftype == "boolean":
        if isinstance(value, bool) or str(value).strip().lower() in {"true", "false", "1", "0", "yes", "no"}:
            return True, ""
        return False, f"Field '{fid}' must be boolean (true/false)."

    if ftype == "integer":
        if isinstance(value, bool):
            return False, f"Field '{fid}' must be an integer."
        try:
            num = int(value)
        except Exception:
            return False, f"Field '{fid}' must be an integer (got {value!r})."
        if ".." in constraint:
            parts = constraint.split("..", 1)
            try:
                lo, hi = int(parts[0]), int(parts[1])
                if num < lo or num > hi:
                    return False, f"Field '{fid}' value {num} outside allowed range {lo}..{hi}."
            except Exception:
                pass
        return True, ""

    if ftype == "enum":
        allowed = [x.strip().lower() for x in constraint.split("|") if x.strip()]
        val_s = str(value).strip().lower()
        if allowed and val_s not in allowed:
            return False, f"Field '{fid}' value '{value}' not in allowed enum: {'|'.join(allowed)}."
        return True, ""

    return True, ""


def validate_answers_against_active_schema(
    db: Session,
    *,
    category_code: str,
    answers: dict[str, Any],
) -> dict[str, Any]:
    """Validate answers dict against active GrievanceCategory required_fields + DynamicFieldDef."""
    cat = db.scalar(select(GrievanceCategory).where(GrievanceCategory.code == category_code.upper()))
    if cat is None:
        return {"valid": False, "missing_fields": [], "invalid_fields": [{"field": "category_code", "error": f"Unknown category {category_code}"}]}

    required = json.loads(cat.required_fields_json or "[]")
    field_defs = {
        f.field_id: {"field_id": f.field_id, "prompt": f.prompt, "type": f.field_type, "constraint": f.constraint_expr}
        for f in db.scalars(select(DynamicFieldDef)).all()
    }
    missing: list[dict[str, str]] = []
    invalid: list[dict[str, str]] = []

    for fid in required:
        fdef = field_defs.get(fid, {"field_id": fid, "prompt": fid, "type": "text", "constraint": ""})
        if fid not in answers or answers[fid] is None or (isinstance(answers[fid], str) and not answers[fid].strip()):
            missing.append({"field_id": fid, "prompt": fdef["prompt"], "type": fdef["type"], "constraint": fdef["constraint"]})
        else:
            ok, err = validate_field_answer(fdef, answers[fid])
            if not ok:
                invalid.append({"field_id": fid, "error": err, "value": str(answers[fid])})

    # Also validate any extra provided answers against active field constraints
    for fid, val in (answers or {}).items():
        if fid in required or fid not in field_defs:
            continue
        ok, err = validate_field_answer(field_defs[fid], val)
        if not ok:
            invalid.append({"field_id": fid, "error": err, "value": str(val)})

    return {
        "valid": len(missing) == 0 and len(invalid) == 0,
        "category_code": cat.code,
        "required_fields": required,
        "missing_fields": missing,
        "invalid_fields": invalid,
    }


def resolve_effective_policy(db: Session, *, category_code: str, taluka: str = "") -> dict[str, Any]:
    """Resolve effective department, SLA days, and review flag combining category master + local_rules.csv."""
    cat = db.scalar(select(GrievanceCategory).where(GrievanceCategory.code == category_code.upper()))
    if cat is None:
        return {"found": False, "category_code": category_code}

    dept = db.get(Department, cat.department_id) if cat.department_id else None
    base_dept_code = dept.code if dept else ""
    base_sla_days = max(1, int(cat.default_sla_hours // 24))
    requires_review = bool(cat.is_sensitive or cat.hide_identity or not cat.auto_resolution_allowed)
    local_override = None

    if taluka.strip():
        lr = db.scalar(
            select(LocalRule).where(
                LocalRule.category_code == cat.code,
                func.lower(LocalRule.taluka) == taluka.strip().lower(),
            )
        )
        if lr is not None:
            local_override = {
                "taluka": lr.taluka,
                "department_code": lr.department_code,
                "sla_days": lr.sla_days,
                "require_review": lr.require_review,
            }
            if lr.department_code:
                base_dept_code = lr.department_code
            if lr.sla_days:
                base_sla_days = lr.sla_days
            # Safety rule: local rule may tighten require_review to True, NEVER weaken sensitive categories!
            if lr.require_review:
                requires_review = True

    return {
        "found": True,
        "category_code": cat.code,
        "version": cat.version,
        "department_code": base_dept_code,
        "sla_days": base_sla_days,
        "requires_human_review": requires_review,
        "is_sensitive": cat.is_sensitive,
        "hide_identity": cat.hide_identity,
        "auto_resolution_allowed": cat.auto_resolution_allowed,
        "evidence_mode": cat.evidence_mode,
        "escalation_hours_expr": cat.escalation_hours_expr,
        "required_fields": json.loads(cat.required_fields_json or "[]"),
        "local_rule_applied": local_override is not None,
        "local_override": local_override,
    }


def apply_official_policy_pack(
    db: Session,
    *,
    version_label: str,
    actor: User,
) -> dict[str, Any]:
    """Apply an official HackFusion policy pack directory (V2, V3, or V4) live without restart."""
    ver_label = version_label.strip().upper()
    if ver_label not in ("V2", "V3", "V4"):
        return {"status": "REJECTED", "error": f"Unsupported pack '{ver_label}'. Expected V2, V3, or V4."}
    ver_num = int(ver_label[1:])

    # Idempotency check
    existing = db.scalar(
        select(PolicySchemaVersion).where(PolicySchemaVersion.version_number == ver_num, PolicySchemaVersion.status == "APPLIED")
    )
    if existing is not None:
        return {
            "status": "ALREADY_APPLIED",
            "idempotent": True,
            "version_label": ver_label,
            "version_number": ver_num,
            "message": f"Official pack {ver_label} is already applied. Zero duplicate work orders created.",
        }

    # Strict version order check (V2 -> V3 -> V4)
    max_applied = db.scalar(
        select(func.max(PolicySchemaVersion.version_number)).where(PolicySchemaVersion.status == "APPLIED")
    )
    current_ver = max_applied if max_applied is not None else 1
    expected_next = current_ver + 1
    if ver_num != expected_next:
        msg = f"Out-of-order pack: active version is V{current_ver}, expected V{expected_next}, received {ver_label}. Previous rules remain active."
        db.add(
            AuditLog(
                actor=actor.id,
                actor_role=actor.role,
                action="POLICY_PACK_REJECTED",
                explanation=msg[:500],
                policy_rule="STRICT_VERSION_ORDER",
            )
        )
        return {"status": "REJECTED", "idempotent": False, "version_label": ver_label, "active_version": f"V{current_ver}", "error": msg, "message": msg}

    pack_path = _pack_dir(ver_label)
    missing_files = [f for f in REQUIRED_PACK_FILES if not (pack_path / f).exists()]
    if missing_files:
        msg = f"Pack {ver_label} missing required files: {', '.join(missing_files)}."
        return {"status": "REJECTED", "error": msg, "message": msg}

    # Load and validate CSVs BEFORE mutating DB
    dept_headers, dept_rows = _read_csv_rows(pack_path / "department_directory.csv")
    cat_headers, cat_rows = _read_csv_rows(pack_path / "grievance_category_master.csv")
    fld_headers, fld_rows = _read_csv_rows(pack_path / "fields.csv")
    lr_headers, lr_rows = _read_csv_rows(pack_path / "local_rules.csv")

    errors: list[str] = []
    for req_col in ("department_id", "department_name"):
        if req_col not in dept_headers:
            errors.append(f"department_directory.csv missing '{req_col}'.")
    for req_col in ("category_id", "category", "sla_days"):
        if req_col not in cat_headers:
            errors.append(f"grievance_category_master.csv missing '{req_col}'.")
    for req_col in ("field_id", "prompt", "type"):
        if req_col not in fld_headers:
            errors.append(f"fields.csv missing '{req_col}'.")
    for row in fld_rows:
        if row.get("type", "").lower() not in VALID_FIELD_TYPES:
            errors.append(f"fields.csv invalid type '{row.get('type')}' for field '{row.get('field_id')}'.")
    for req_col in ("category_id", "taluka", "sla_days"):
        if req_col not in lr_headers:
            errors.append(f"local_rules.csv missing '{req_col}'.")
    if errors:
        msg = " ".join(errors)
        return {"status": "REJECTED", "error": msg, "message": f"{ver_label} validation failed; V{current_ver} remains active."}

    # Ensure V1 baseline record exists
    if db.scalar(select(PolicySchemaVersion).where(PolicySchemaVersion.version_number == 1)) is None:
        db.add(
            PolicySchemaVersion(
                version_number=1,
                version_label="V1",
                status="APPLIED",
                description="Baseline official HackFusion 4.0 V1 synthetic dataset (20 depts, 30 categories).",
                payload_json="{}",
                applied_by="SYSTEM_SEED",
                idempotency_key="policy-pack-V1",
            )
        )
        db.flush()

    # 1. Upsert Departments (D001–D028)
    dept_by_code: dict[str, Department] = {d.code: d for d in db.scalars(select(Department)).all()}
    depts_upserted = 0
    for row in dept_rows:
        code = row.get("department_id", "").upper()
        name = row.get("department_name", "")
        if not code or not name:
            continue
        dept = dept_by_code.get(code)
        if dept is None:
            dept = Department(
                code=code,
                name=name,
                description=row.get("service_scope", ""),
                jurisdiction_scope=row.get("jurisdiction_mapping") or row.get("jurisdiction_type", ""),
                contact_email=row.get("contact_email_demo", ""),
                mock_webhook_id=row.get("mock_webhook_id", ""),
                contact_channel=row.get("contact_channel", "Mock email + mock webhook"),
                source_ref=f"{ver_label}/department_directory.csv",
                is_demo=True,
                is_active=True,
            )
            db.add(dept)
            db.flush()
            dept_by_code[code] = dept
        else:
            dept.name = name
            dept.description = row.get("service_scope", dept.description)
            dept.mock_webhook_id = row.get("mock_webhook_id") or dept.mock_webhook_id
            dept.contact_channel = row.get("contact_channel") or dept.contact_channel
            dept.source_ref = f"{ver_label}/department_directory.csv"
        depts_upserted += 1

    # 2. Upsert DynamicFieldDef (fields.csv)
    fields_upserted = 0
    for row in fld_rows:
        fid = row.get("field_id", "").strip()
        if not fid:
            continue
        fdef = db.scalar(select(DynamicFieldDef).where(DynamicFieldDef.field_id == fid))
        if fdef is None:
            fdef = DynamicFieldDef(
                field_id=fid,
                prompt=row.get("prompt", fid),
                field_type=row.get("type", "text").lower(),
                constraint_expr=row.get("constraint", ""),
                version=ver_num,
            )
            db.add(fdef)
        else:
            fdef.prompt = row.get("prompt", fdef.prompt)
            fdef.field_type = row.get("type", fdef.field_type).lower()
            fdef.constraint_expr = row.get("constraint", "")
            fdef.version = ver_num
        fields_upserted += 1

    # 3. Upsert Categories (grievance_category_master.csv)
    cats_upserted = 0
    for row in cat_rows:
        code = row.get("category_id", "").upper()
        name = row.get("category", "")
        if not code or not name:
            continue
        dept_code = row.get("responsible_department_id", "").upper()
        dept = dept_by_code.get(dept_code)
        sla_days = max(1, int(float(row.get("sla_days") or 3)))
        sensitive = _to_bool(row.get("sensitive"))
        hide_id = _to_bool(row.get("identity_hiding"))
        # Safety invariant: sensitive / identity_hiding categories NEVER allow auto-resolution
        auto_allowed = False if (sensitive or hide_id) else _to_bool(row.get("auto_resolution_allowed"))
        req_fields = [x.strip() for x in (row.get("required_fields") or "").split("|") if x.strip()]
        evidence_mode = (row.get("evidence_mode") or "officer_note").strip()
        esc_hours = (row.get("escalation_hours") or "").strip()

        cat = db.scalar(select(GrievanceCategory).where(GrievanceCategory.code == code))
        if cat is None:
            cat = GrievanceCategory(
                code=code,
                name=name,
                subcategory=row.get("subcategory", ""),
                department_id=dept.id if dept else None,
                is_sensitive=sensitive,
                hide_identity=hide_id,
                auto_resolution_allowed=auto_allowed,
                default_assignee=row.get("default_assignee", ""),
                default_sla_hours=sla_days * 24,
                required_fields_json=json.dumps(req_fields),
                evidence_mode=evidence_mode,
                escalation_hours_expr=esc_hours,
                source_row_json=json.dumps(row, ensure_ascii=False),
                version=ver_num,
                is_demo=True,
                is_active=True,
            )
            db.add(cat)
        else:
            cat.name = name
            cat.subcategory = row.get("subcategory", cat.subcategory)
            cat.department_id = dept.id if dept else cat.department_id
            cat.is_sensitive = sensitive
            cat.hide_identity = hide_id
            cat.auto_resolution_allowed = auto_allowed
            cat.default_assignee = row.get("default_assignee", cat.default_assignee)
            cat.default_sla_hours = sla_days * 24
            cat.required_fields_json = json.dumps(req_fields)
            cat.evidence_mode = evidence_mode
            cat.escalation_hours_expr = esc_hours
            cat.source_row_json = json.dumps(row, ensure_ascii=False)
            cat.version = ver_num
        cats_upserted += 1

    # 4. Upsert Local Rules (local_rules.csv)
    rules_upserted = 0
    for row in lr_rows:
        c_code = row.get("category_id", "").upper()
        taluka = row.get("taluka", "").strip()
        if not c_code or not taluka:
            continue
        lr = db.scalar(select(LocalRule).where(LocalRule.category_code == c_code, LocalRule.taluka == taluka))
        if lr is None:
            lr = LocalRule(
                category_code=c_code,
                taluka=taluka,
                department_code=row.get("department_id", "").upper(),
                sla_days=max(1, int(float(row.get("sla_days") or 3))),
                require_review=_to_bool(row.get("require_review")),
                version=ver_num,
            )
            db.add(lr)
        else:
            lr.department_code = row.get("department_id", "").upper()
            lr.sla_days = max(1, int(float(row.get("sla_days") or 3)))
            lr.require_review = _to_bool(row.get("require_review"))
            lr.version = ver_num
        rules_upserted += 1

    db.flush()

    # 5. Migrate OPEN live grievances (preserve ID & history, recalculate deadline from original created_at!)
    open_statuses = {
        "SUBMITTED", "AI_ANALYSIS", "AWAITING_REVIEW", "ASSIGNED",
        "UNDER_INVESTIGATION", "ACTION_IN_PROGRESS", "RESOLUTION_PROPOSED",
        "DISPUTED", "REOPENED", "ESCALATED",
    }
    open_cases = db.scalars(
        select(Grievance)
        .options(selectinload(Grievance.category), selectinload(Grievance.location))
        .where(Grievance.status.in_(open_statuses))
    ).all()
    migrated_count = 0
    work_orders_created = 0
    for g in open_cases:
        if not g.category:
            continue
        taluka = g.location.taluka if g.location else ""
        eff = resolve_effective_policy(db, category_code=g.category.code, taluka=taluka)
        if not eff.get("found"):
            continue
        new_dept = dept_by_code.get(eff["department_code"]) if eff.get("department_code") else None
        if new_dept:
            g.department_id = new_dept.id
        created_at = g.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        g.sla_deadline = created_at + timedelta(hours=int(eff["sla_days"]) * 24)
        extra = json.loads(g.extra_fields_json or "{}")
        val = validate_answers_against_active_schema(db, category_code=g.category.code, answers=extra)
        missing_ids = [m["field_id"] for m in val.get("missing_fields", [])]
        g.missing_dynamic_fields_json = json.dumps(missing_ids)
        _, created = ensure_work_order(
            db,
            grievance=g,
            department=new_dept,
            assignee=g.category.default_assignee,
            summary=f"[{ver_label}] Migrated {g.reference_number} -> {eff['department_code']} | SLA {eff['sla_days']}d",
            policy_version=ver_num,
            idempotency_key=f"wo-{g.id}-{ver_label}",
        )
        if created:
            work_orders_created += 1
        migrated_count += 1

    desc = (
        f"Official HackFusion {ver_label} pack applied: {depts_upserted} depts, "
        f"{cats_upserted} categories, {fields_upserted} dynamic fields, {rules_upserted} taluka local rules."
    )
    db.add(
        PolicySchemaVersion(
            version_number=ver_num,
            version_label=ver_label,
            status="APPLIED",
            description=desc,
            payload_json=json.dumps({
                "departments": depts_upserted,
                "categories": cats_upserted,
                "fields": fields_upserted,
                "local_rules": rules_upserted,
                "work_orders_created": work_orders_created,
            }),
            affected_grievances_count=migrated_count,
            applied_by=actor.id,
            idempotency_key=f"policy-pack-{ver_label}",
        )
    )
    db.add(
        AuditLog(
            actor=actor.id,
            actor_role=actor.role,
            action="OFFICIAL_POLICY_PACK_APPLIED",
            explanation=desc[:500],
            policy_rule=f"LIVE_POLICY_{ver_label}",
            tool_result=f"migrated={migrated_count}, work_orders_created={work_orders_created}",
        )
    )
    db.flush()

    return {
        "status": "APPLIED",
        "idempotent": False,
        "version_label": ver_label,
        "version_number": ver_num,
        "departments_upserted": depts_upserted,
        "categories_upserted": cats_upserted,
        "fields_upserted": fields_upserted,
        "local_rules_upserted": rules_upserted,
        "affected_grievances_count": migrated_count,
        "work_orders_created": work_orders_created,
        "message": f"Official {ver_label} pack applied live! {cats_upserted} categories, {fields_upserted} fields, {rules_upserted} local rules active.",
    }


def evaluate_policy_cases(db: Session, *, version_label: str = "V2", limit: int = 500) -> dict[str, Any]:
    """Evaluate real policy_cases.csv rows against active DB schema + taluka local_rules."""
    ver = version_label.strip().upper()
    path = _pack_dir(ver) / "policy_cases.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found.")

    _, rows = _read_csv_rows(path)
    total_in_file = len(rows)
    sample = rows[: max(1, min(limit, total_in_file))]

    # Preload categories, fields, local rules into memory for ultra-fast evaluation
    cats = {c.code: c for c in db.scalars(select(GrievanceCategory)).all()}
    depts = {d.id: d.code for d in db.scalars(select(Department)).all()}
    field_defs = {
        f.field_id: {"field_id": f.field_id, "prompt": f.prompt, "type": f.field_type, "constraint": f.constraint_expr}
        for f in db.scalars(select(DynamicFieldDef)).all()
    }
    local_rules = {
        (lr.category_code, lr.taluka.lower()): lr
        for lr in db.scalars(select(LocalRule)).all()
    }

    stats = {
        "version_file": ver,
        "total_in_file": total_in_file,
        "evaluated": len(sample),
        "new_count": 0,
        "open_count": 0,
        "ready_count": 0,
        "missing_fields_count": 0,
        "invalid_answers_count": 0,
        "local_rule_overrides_applied": 0,
        "human_review_required_count": 0,
    }
    previews: list[dict[str, Any]] = []

    for row in sample:
        state = (row.get("state") or "NEW").upper()
        if state == "OPEN":
            stats["open_count"] += 1
        else:
            stats["new_count"] += 1

        c_code = (row.get("category_id") or "").upper()
        taluka = (row.get("taluka") or "").strip()
        try:
            answers = json.loads(row.get("answers_json") or "{}")
            if not isinstance(answers, dict):
                answers = {}
        except Exception:
            answers = {}

        cat = cats.get(c_code)
        if cat is None:
            continue

        dept_code = depts.get(cat.department_id, "") if cat.department_id else ""
        sla_days = max(1, int(cat.default_sla_hours // 24))
        require_review = bool(cat.is_sensitive or cat.hide_identity or not cat.auto_resolution_allowed)
        lr = local_rules.get((c_code, taluka.lower()))
        if lr:
            stats["local_rule_overrides_applied"] += 1
            if lr.department_code:
                dept_code = lr.department_code
            sla_days = lr.sla_days
            if lr.require_review:
                require_review = True
        if require_review:
            stats["human_review_required_count"] += 1

        required = json.loads(cat.required_fields_json or "[]")
        missing = [fid for fid in required if fid not in answers or answers[fid] in (None, "")]
        invalid: list[str] = []
        for fid, val in answers.items():
            if fid in field_defs and val not in (None, ""):
                ok, err = validate_field_answer(field_defs[fid], val)
                if not ok:
                    invalid.append(err)

        if missing:
            stats["missing_fields_count"] += 1
        if invalid:
            stats["invalid_answers_count"] += 1
        if not missing and not invalid:
            stats["ready_count"] += 1

        if len(previews) < 12:
            previews.append({
                "test_id": row.get("test_id"),
                "state": state,
                "category_id": c_code,
                "taluka": taluka,
                "department_code": dept_code,
                "sla_days": sla_days,
                "local_rule_applied": lr is not None,
                "require_review": require_review,
                "missing_fields": missing,
                "invalid_errors": invalid,
            })

    return {**stats, "sample_results": previews}
