import csv
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Department, GrievanceCategory, HistoricalCase, Officer, SlaRule, User
from app.services.platform import audit

EXPECTED_HEADERS = {
    "department_directory.csv": [
        "department_id",
        "department_name",
        "service_scope",
        "jurisdiction_type",
        "jurisdiction_mapping",
        "contact_email_demo",
        "contact_channel",
        "mock_webhook_id",
    ],
    "grievance_category_master.csv": [
        "category_id",
        "category",
        "subcategory",
        "responsible_department_id",
        "default_assignee",
        "sla_days",
        "sensitive",
        "identity_hiding",
        "default_priority",
        "auto_resolution_allowed",
    ],
    "mock_grievance_history.csv": [
        "grievance_id",
        "complaint_text",
        "category_id",
        "category",
        "subcategory",
        "department_id",
        "broad_location_taluka",
        "broad_location_locality",
        "submission_date",
        "resolution_date",
        "status",
        "resolution_text",
        "citizen_feedback",
        "priority",
        "sla_days",
        "sensitive",
        "identity_hiding",
        "resolution_actor",
        "ai_auto_closed",
    ],
}


def _to_bool(val: str | None) -> bool:
    if val is None:
        return False
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _to_int(val: str | None, default: int = 3) -> int:
    try:
        return max(1, int(float(str(val).strip())))
    except Exception:
        return default


def _parse_date(val: str | None) -> datetime | None:
    if not val:
        return None
    raw = str(val).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except Exception:
            continue
    return None


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        rows = [{k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in row.items() if k} for row in reader]
    return headers, rows


def _ensure_dept_officer(db: Session, dept: Department, idx: int) -> bool:
    existing_officer = db.scalar(select(Officer).where(Officer.department_id == dept.id))
    if existing_officer:
        return False
    safe_code = "".join(ch.lower() for ch in dept.code if ch.isalnum()) or f"dept{idx}"
    email = f"{safe_code}@grievance360.local"
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            full_name=f"{dept.name} Officer",
            email=email,
            mobile=f"910000{idx:04d}"[:10],
            password_hash=hash_password("Demo@12345"),
            role="OFFICER",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
    db.add(
        Officer(
            user_id=user.id,
            department_id=dept.id,
            designation="Nodal Grievance Officer",
            district=dept.jurisdiction_scope or "District",
            taluka="",
            is_reviewer=False,
        )
    )
    return True


def import_hackfusion_datasets(db: Session, raw_dir: Path, actor_id: str) -> dict:
    """Validate and import the 3 official HackFusion 4.0 CSV datasets in relational order."""
    report = {
        "departments_imported": 0,
        "officers_created": 0,
        "categories_imported": 0,
        "sla_rules_created": 0,
        "historical_cases_imported": 0,
        "errors": [],
        "missing_files": [],
    }

    dept_path = raw_dir / "department_directory.csv"
    cat_path = raw_dir / "grievance_category_master.csv"
    hist_path = raw_dir / "mock_grievance_history.csv"

    for p in (dept_path, cat_path, hist_path):
        if not p.exists():
            report["missing_files"].append(p.name)

    # 1. Import Departments
    dept_by_code: dict[str, Department] = {
        d.code: d for d in db.scalars(select(Department)).all()
    }
    if dept_path.exists():
        headers, rows = _read_csv(dept_path)
        missing_cols = [c for c in ("department_id", "department_name") if c not in headers]
        if missing_cols:
            report["errors"].append(f"department_directory.csv missing columns: {missing_cols}")
        else:
            for idx, row in enumerate(rows, start=1):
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
                        source_ref="department_directory.csv",
                        is_demo=False,
                    )
                    db.add(dept)
                    db.flush()
                    dept_by_code[code] = dept
                    report["departments_imported"] += 1
                else:
                    dept.name = name
                    dept.description = row.get("service_scope", dept.description)
                    dept.jurisdiction_scope = row.get("jurisdiction_mapping") or dept.jurisdiction_scope
                    dept.contact_email = row.get("contact_email_demo") or dept.contact_email
                    dept.mock_webhook_id = row.get("mock_webhook_id") or dept.mock_webhook_id
                    dept.contact_channel = row.get("contact_channel") or dept.contact_channel
                    dept.source_ref = "department_directory.csv"
                    dept.is_demo = False
                if _ensure_dept_officer(db, dept, idx):
                    report["officers_created"] += 1
            db.flush()

    # 2. Import Grievance Category Master + SLA rules
    if cat_path.exists():
        headers, rows = _read_csv(cat_path)
        missing_cols = [c for c in ("category_id", "category") if c not in headers]
        if missing_cols:
            report["errors"].append(f"grievance_category_master.csv missing columns: {missing_cols}")
        else:
            for row in rows:
                code = row.get("category_id", "").upper()
                name = row.get("category", "")
                if not code or not name:
                    continue
                dept_code = row.get("responsible_department_id", "").upper()
                dept = dept_by_code.get(dept_code)
                sla_days = _to_int(row.get("sla_days"), default=3)
                sla_hours = sla_days * 24
                sensitive = _to_bool(row.get("sensitive"))
                hide_identity = _to_bool(row.get("identity_hiding"))
                auto_allowed = _to_bool(row.get("auto_resolution_allowed")) if row.get("auto_resolution_allowed") != "" else (not sensitive)
                default_assignee = row.get("default_assignee", "")

                cat = db.scalar(select(GrievanceCategory).where(GrievanceCategory.code == code))
                if cat is None:
                    cat = GrievanceCategory(
                        code=code,
                        name=name,
                        subcategory=row.get("subcategory", ""),
                        department_id=dept.id if dept else None,
                        is_sensitive=sensitive,
                        hide_identity=hide_identity,
                        auto_resolution_allowed=auto_allowed,
                        default_assignee=default_assignee,
                        default_sla_hours=sla_hours,
                        source_row_json=json.dumps(row, ensure_ascii=False),
                        is_demo=False,
                    )
                    db.add(cat)
                    db.flush()
                    report["categories_imported"] += 1
                else:
                    cat.name = name
                    cat.subcategory = row.get("subcategory", cat.subcategory)
                    cat.department_id = dept.id if dept else cat.department_id
                    cat.is_sensitive = sensitive
                    cat.hide_identity = hide_identity
                    cat.auto_resolution_allowed = auto_allowed
                    cat.default_assignee = default_assignee
                    cat.default_sla_hours = sla_hours
                    cat.source_row_json = json.dumps(row, ensure_ascii=False)
                    cat.is_demo = False
                    cat.version += 1

                existing_sla = db.scalar(select(SlaRule).where(SlaRule.category_id == cat.id))
                if existing_sla is None:
                    db.add(
                        SlaRule(
                            department_id=dept.id if dept else None,
                            category_id=cat.id,
                            duration_hours=sla_hours,
                            warning_threshold_pct=75,
                            escalation_level_1_hours=max(12, sla_hours // 4),
                            label=f"SLA · {name} ({sla_days}d)",
                            is_demo=False,
                        )
                    )
                    report["sla_rules_created"] += 1
            db.flush()

    # 3. Import Historical Cases for RAG & Predictive SLA
    if hist_path.exists():
        headers, rows = _read_csv(hist_path)
        missing_cols = [c for c in ("grievance_id", "complaint_text") if c not in headers]
        if missing_cols:
            report["errors"].append(f"mock_grievance_history.csv missing columns: {missing_cols}")
        else:
            existing_ids = set(db.scalars(select(HistoricalCase.source_id)).all())
            for row in rows:
                source_id = row.get("grievance_id", "")
                if not source_id or source_id in existing_ids:
                    continue
                sub_dt = _parse_date(row.get("submission_date"))
                res_dt = _parse_date(row.get("resolution_date"))
                res_days = None
                if sub_dt and res_dt and res_dt >= sub_dt:
                    res_days = (res_dt - sub_dt).days
                db.add(
                    HistoricalCase(
                        source_id=source_id,
                        title=f"{row.get('category', 'Grievance')} - {row.get('subcategory', '')}".strip(" -")[:250],
                        description=row.get("complaint_text", ""),
                        category_code=row.get("category_id", "").upper(),
                        department_code=row.get("department_id", "").upper(),
                        district=row.get("broad_location_taluka") or row.get("broad_location_locality", ""),
                        resolution_summary=row.get("resolution_text", ""),
                        resolution_days=res_days,
                        is_demo=False,
                    )
                )
                existing_ids.add(source_id)
                report["historical_cases_imported"] += 1

    audit(
        db,
        actor=actor_id,
        actor_role="ADMIN",
        action="DATASETS_IMPORTED",
        explanation=(
            f"Depts: {report['departments_imported']}, "
            f"Categories: {report['categories_imported']}, "
            f"Officers: {report['officers_created']}, "
            f"History: {report['historical_cases_imported']}"
        ),
        tool_result="COMPLETED" if not report["errors"] else "PARTIAL_WITH_ERRORS",
    )
    db.commit()
    return report
