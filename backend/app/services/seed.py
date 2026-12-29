import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    AgentTrace,
    CitizenProfile,
    Department,
    Grievance,
    GrievanceCategory,
    GrievanceLocation,
    HistoricalCase,
    IncidentGrievance,
    IncidentGroup,
    Officer,
    PolicyConfig,
    SlaRule,
    StatusHistory,
    User,
)
from app.services.platform import notify

DEMO_PASSWORD = "Demo@12345"

# Deterministic roster mapping for the 20 official departments (D001-D020)
# Keeping officer@grievance360.demo as D002 Water Supply Duty Officer for continuity.
OFFICER_ROSTER = {
    "D001": ("d001.officer@grievance360.demo", "Sneha Patil", "9000000101", "Junior Engineer"),
    "D002": ("officer@grievance360.demo", "Rahul Deshmukh", "9000000002", "Assistant Engineer"),
    "D003": ("d003.officer@grievance360.demo", "Mahesh Wagh", "9000000103", "Sanitary Inspector"),
    "D004": ("d004.officer@grievance360.demo", "Dr. Priya Kale", "9000000104", "Medical Officer"),
    "D005": ("d005.officer@grievance360.demo", "Vikram Shinde", "9000000105", "Substation Officer"),
    "D006": ("d006.officer@grievance360.demo", "Anjali More", "9000000106", "Naib Tahsildar"),
    "D007": ("d007.officer@grievance360.demo", "Suresh Jadhav", "9000000107", "Block Development Officer"),
    "D008": ("d008.officer@grievance360.demo", "Kavita Joshi", "9000000108", "Municipal Officer"),
    "D009": ("d009.officer@grievance360.demo", "Rajesh Pawar", "9000000109", "District Officer"),
    "D010": ("d010.officer@grievance360.demo", "Sunita Kamble", "9000000110", "Social Welfare Officer"),
    "D011": ("d011.officer@grievance360.demo", "Prakash Sawant", "9000000111", "Education Officer"),
    "D012": ("d012.officer@grievance360.demo", "Deepak Bhosale", "9000000112", "Transport Inspector"),
    "D013": ("d013.officer@grievance360.demo", "Ramesh Chavan", "9000000113", "Agriculture Officer"),
    "D014": ("d014.officer@grievance360.demo", "Dr. Nilesh Kulkarni", "9000000114", "Veterinary Officer"),
    "D015": ("d015.officer@grievance360.demo", "Meena Gokhale", "9000000115", "Supply Officer"),
    "D016": ("d016.officer@grievance360.demo", "Inspector Ajay Rane", "9000000116", "Public Safety Liaison"),
    "D017": ("d017.officer@grievance360.demo", "Savita Deshpande", "9000000117", "Women Support Officer"),
    "D018": ("d018.officer@grievance360.demo", "Neha Kulkarni", "9000000118", "Child Protection Officer"),
    "D019": ("d019.officer@grievance360.demo", "Amit Tiwari", "9000000119", "Disaster Response Officer"),
    "D020": ("d020.officer@grievance360.demo", "Sanjay Kulkarni", "9000000120", "District Coordination Officer"),
}


def _to_bool(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def _user(db: Session, **kwargs) -> User:
    existing = db.scalar(select(User).where(User.email == kwargs["email"]))
    if existing:
        return existing
    user = User(**kwargs)
    db.add(user)
    db.flush()
    return user


def import_official_category_master(db: Session) -> tuple[dict[str, Department], dict[str, GrievanceCategory]]:
    """Load exact official departments (D001-D020) and categories (C001-C030) from data/raw/grievance_category_master.csv."""
    csv_path = Path(settings.raw_data_dir) / "grievance_category_master.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing official CSV file: {csv_path}")

    departments: dict[str, Department] = {
        row.code: row for row in db.scalars(select(Department)).all()
    }
    categories: dict[str, GrievanceCategory] = {
        row.code: row for row in db.scalars(select(GrievanceCategory)).all()
    }

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw_row in reader:
            dept_id = raw_row["responsible_department_id"].strip()
            dept_name = raw_row["responsible_department"].strip()
            cat_code = raw_row["category_id"].strip()
            cat_name = raw_row["category"].strip()
            sub_name = raw_row["subcategory"].strip()
            sla_days = int(raw_row["sla_days"].strip())
            sla_hours = sla_days * 24
            sensitive = _to_bool(raw_row["sensitive"])
            hide_identity = _to_bool(raw_row["identity_hiding"])
            default_priority = raw_row["default_priority"].strip().upper()
            policy_note = raw_row["policy_note"].strip()

            dept = departments.get(dept_id)
            if dept is None:
                dept = Department(
                    code=dept_id,
                    name=dept_name,
                    description=f"Official department ({dept_id}) mapped from grievance_category_master.csv",
                    jurisdiction_scope="District / State Civic Operations",
                    contact_email=f"{dept_id.lower()}@grievance360.demo",
                    source_ref="grievance_category_master.csv",
                    is_demo=False,
                    is_active=True,
                )
                db.add(dept)
                db.flush()
                departments[dept_id] = dept

            category = categories.get(cat_code)
            if category is None:
                category = GrievanceCategory(
                    code=cat_code,
                    name=cat_name,
                    subcategory=sub_name,
                    department_id=dept.id,
                    is_sensitive=sensitive,
                    hide_identity=hide_identity,
                    default_sla_hours=sla_hours,
                    source_row_json=json.dumps(raw_row, ensure_ascii=False),
                    is_demo=False,
                    is_active=True,
                )
                db.add(category)
                db.flush()
                categories[cat_code] = category

                db.add(
                    SlaRule(
                        department_id=dept.id,
                        category_id=category.id,
                        duration_hours=sla_hours,
                        warning_threshold_pct=75,
                        escalation_level_1_hours=max(6, sla_hours // 4),
                        label=f"{cat_code} · {sub_name} ({sla_days}d · {default_priority})",
                        is_demo=False,
                    )
                )
            else:
                category.name = cat_name
                category.subcategory = sub_name
                category.department_id = dept.id
                category.is_sensitive = sensitive
                category.hide_identity = hide_identity
                category.default_sla_hours = sla_hours
                category.source_row_json = json.dumps(raw_row, ensure_ascii=False)
                category.is_demo = False
                _ = policy_note

    db.flush()
    return departments, categories


def ensure_department_officers(db: Session) -> None:
    """Idempotently ensure one duty officer per official department while keeping strictly one Admin."""
    dept_map = {row.code: row for row in db.scalars(select(Department)).all()}
    password = hash_password(DEMO_PASSWORD)
    changed = False
    for dept_code, (email, name, mobile, designation) in OFFICER_ROSTER.items():
        dept = dept_map.get(dept_code)
        if not dept:
            continue
        existing = db.scalar(select(User).where(User.email == email))
        if existing is None:
            existing = User(
                full_name=name,
                email=email,
                mobile=mobile,
                password_hash=password,
                role="OFFICER",
                is_active=True,
                is_verified=True,
            )
            db.add(existing)
            db.flush()
            changed = True
        officer = db.scalar(select(Officer).where(Officer.user_id == existing.id))
        if officer is None:
            db.add(
                Officer(
                    user_id=existing.id,
                    department_id=dept.id,
                    designation=designation,
                    district="Nanded",
                    taluka="District HQ",
                    is_reviewer=dept_code in {"D002", "D004", "D005", "D016", "D017", "D018", "D020"},
                )
            )
            changed = True
        elif officer.department_id != dept.id:
            officer.department_id = dept.id
            changed = True
    if changed:
        db.commit()


def import_department_directory(db: Session) -> dict[str, Department]:
    """Load all 20 departments (D001-D020) from data/raw/department_directory.csv."""
    csv_path = Path(settings.raw_data_dir) / "department_directory.csv"
    if not csv_path.exists():
        return {}
    departments: dict[str, Department] = {
        row.code: row for row in db.scalars(select(Department)).all()
    }
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for raw_row in csv.DictReader(handle):
            dept_id = raw_row["department_id"].strip()
            dept_name = raw_row["department_name"].strip()
            service_scope = raw_row["service_scope"].strip()
            jurisdiction = f"{raw_row['jurisdiction_type'].strip()} · {raw_row['jurisdiction_mapping'].strip()}"
            contact_email = raw_row["contact_email_demo"].strip()
            webhook = raw_row["mock_webhook_id"].strip()
            dept = departments.get(dept_id)
            if dept is None:
                dept = Department(
                    code=dept_id,
                    name=dept_name,
                    description=f"{service_scope} | Channel: {raw_row['contact_channel'].strip()} ({webhook})",
                    jurisdiction_scope=jurisdiction[:180],
                    contact_email=contact_email,
                    source_ref="department_directory.csv",
                    is_demo=True,
                    is_active=True,
                )
                db.add(dept)
                db.flush()
                departments[dept_id] = dept
            else:
                dept.name = dept_name
                dept.description = f"{service_scope} | Channel: {raw_row['contact_channel'].strip()} ({webhook})"
                dept.jurisdiction_scope = jurisdiction[:180]
                dept.contact_email = contact_email
                dept.source_ref = "department_directory.csv"
    db.flush()
    return departments


def import_historical_cases(db: Session) -> int:
    """Load all 800 synthetic historical grievances from data/raw/mock_grievance_history.csv for RAG & SLA analysis."""
    csv_path = Path(settings.raw_data_dir) / "mock_grievance_history.csv"
    if not csv_path.exists():
        return 0
    existing_ids = set(db.scalars(select(HistoricalCase.source_id)).all())
    added = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for raw_row in csv.DictReader(handle):
            gid = raw_row["grievance_id"].strip()
            if gid in existing_ids:
                continue
            sub_date = raw_row.get("submission_date", "").strip()
            res_date = raw_row.get("resolution_date", "").strip()
            res_days = None
            if sub_date and res_date:
                try:
                    d1 = datetime.strptime(sub_date, "%Y-%m-%d").date()
                    d2 = datetime.strptime(res_date, "%Y-%m-%d").date()
                    res_days = max(0, (d2 - d1).days)
                except ValueError:
                    res_days = None
            taluka = raw_row.get("broad_location_taluka", "").strip()
            locality = raw_row.get("broad_location_locality", "").strip()
            db.add(
                HistoricalCase(
                    source_id=gid,
                    title=f"{raw_row.get('category', '').strip()} · {raw_row.get('subcategory', '').strip()}"[:250],
                    description=raw_row.get("complaint_text", "").strip(),
                    category_code=raw_row.get("category_id", "").strip(),
                    department_code=raw_row.get("department_id", "").strip(),
                    district=f"{taluka} / {locality}".strip(" /"),
                    resolution_summary=raw_row.get("resolution_text", "").strip()
                    or f"Status: {raw_row.get('status', '').strip()} (not yet resolved)",
                    resolution_days=res_days,
                    is_demo=True,
                )
            )
            added += 1
    if added:
        db.commit()
    return added


def seed_database(db: Session) -> None:
    # Always ensure official CSV master data, department directory, 800 historical cases, and 20 officers exist
    if db.scalar(select(Department).where(Department.code == "D001")):
        import_department_directory(db)
        import_historical_cases(db)
        ensure_department_officers(db)
        return

    import_department_directory(db)
    departments, categories = import_official_category_master(db)
    import_historical_cases(db)
    password = hash_password(DEMO_PASSWORD)

    # Strictly ONE Administrator account
    _user(
        db,
        full_name="Asha Kulkarni",
        email="admin@grievance360.demo",
        mobile="9000000001",
        password_hash=password,
        role="ADMIN",
        is_active=True,
        is_verified=True,
    )

    citizen = _user(
        db,
        full_name="Meera Jadhav",
        email="citizen@grievance360.demo",
        mobile="9000000003",
        password_hash=password,
        role="CITIZEN",
        is_active=True,
        is_verified=True,
    )
    citizen_two = _user(
        db,
        full_name="Imran Shaikh",
        email="citizen2@grievance360.demo",
        mobile="9000000004",
        password_hash=password,
        role="CITIZEN",
        is_active=True,
        is_verified=True,
    )
    if db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == citizen.id)) is None:
        db.add(CitizenProfile(user_id=citizen.id, district="Nanded", taluka="Nanded", village_ward="Ward 12", preferred_language="mr", consent_accepted_at=datetime.now(timezone.utc)))
    if db.scalar(select(CitizenProfile).where(CitizenProfile.user_id == citizen_two.id)) is None:
        db.add(CitizenProfile(user_id=citizen_two.id, district="Nanded", taluka="Nanded", village_ward="Ward 12", preferred_language="hi", consent_accepted_at=datetime.now(timezone.utc)))

    db.commit()
    ensure_department_officers(db)

    # Find Water Supply officer (D002) for initial sample assignment
    water_dept = departments["D002"]
    water_officer = db.scalar(select(Officer).where(Officer.department_id == water_dept.id))
    water_officer_uid = water_officer.user_id if water_officer else None

    if not db.scalar(select(Grievance).limit(1)):
        now = datetime.now(timezone.utc)
        samples = [
            ("GRV-2026-001001", citizen, "C003", "ASSIGNED", "The municipal tap in Ward 12 has been leaking for three days and the lane is flooded.", "en", "High", now - timedelta(days=2)),
            ("GRV-2026-001002", citizen, "C001", "UNDER_INVESTIGATION", "The approach road near the school has deep potholes after the rain.", "en", "High", now - timedelta(days=4)),
            ("GRV-2026-001003", citizen_two, "C003", "ASSIGNED", "Ward 12 main pipeline near the community hall is leaking into the street.", "en", "High", now - timedelta(hours=8)),
            ("GRV-2026-001004", citizen, "C017", "AWAITING_REVIEW", "Harassment concern near the evening bus stop. Please keep my identity hidden.", "en", "Critical", now - timedelta(hours=10)),
            ("GRV-2026-001005", citizen_two, "C009", "RESOLVED", "Street lights on Lane 4 stayed off for a week.", "en", "Medium", now - timedelta(days=8)),
        ]
        created = []
        for reference, owner, code, status, text, language, priority, created_at in samples:
            category = categories[code]
            item = Grievance(
                reference_number=reference,
                citizen_id=owner.id,
                category_id=category.id,
                department_id=category.department_id,
                assigned_officer_id=water_officer_uid if code == "C003" else None,
                original_text=text,
                original_language=language,
                translated_text=text,
                status=status,
                priority=priority,
                is_sensitive=category.is_sensitive,
                hide_identity=category.hide_identity,
                policy_status="HUMAN_REVIEW_REQUIRED" if category.is_sensitive else "ROUTED",
                ai_confidence=0.91 if not category.is_sensitive else 0.89,
                human_reviewed=False,
                sla_deadline=created_at + timedelta(hours=category.default_sla_hours),
                sla_risk_level="HIGH" if status == "AWAITING_REVIEW" else "MEDIUM",
                is_demo=True,
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(item)
            db.flush()
            db.add(GrievanceLocation(grievance_id=item.id, district="Nanded", taluka="Nanded", village_ward="Ward 12", address_landmark="Near community hall"))
            db.add(StatusHistory(grievance_id=item.id, from_status=None, to_status=status, actor_id=owner.id, actor_role="CITIZEN", remarks="Initial record routed using official grievance_category_master.csv.", created_at=created_at))
            created.append(item)

        water_items = [item for item in created if item.category_id == categories["C003"].id][:2]
        incident = IncidentGroup(incident_code="INC-2026-001", title="Ward 12 pipeline leakage cluster", department_id=water_dept.id, status="CANDIDATE", confidence=0.81)
        db.add(incident)
        db.flush()
        for item, score in zip(water_items, (0.84, 0.78)):
            db.add(IncidentGrievance(incident_id=incident.id, grievance_id=item.id, semantic_score=score, geo_score=0.9, temporal_score=0.65, combined_score=score))

        db.add(AgentTrace(workflow_id="intake-001", trace_id="tr01", grievance_id=created[0].id, agent_name="INTAKE", status="COMPLETED", latency_ms=16, token_usage=0, redacted_payload_json=json.dumps({"language": "en", "category_id": "C003", "department_id": "D002"})))
        db.add(AgentTrace(workflow_id="policy-004", trace_id="tr02", grievance_id=created[3].id, agent_name="POLICY", status="COMPLETED", latency_ms=9, token_usage=0, redacted_payload_json=json.dumps({"policy_rule": "SENSITIVE_NEVER_AUTO_CLOSE", "category_id": "C017", "pii": "redacted"})))

        if water_officer_uid:
            notify(db, user_id=citizen.id, grievance_id=created[0].id, template="COMPLAINT_SUBMITTED", title="Complaint GRV-2026-001001 submitted", body="Routed to Water Supply Department (D002).")
            notify(db, user_id=water_officer_uid, grievance_id=created[0].id, template="COMPLAINT_ASSIGNED", title="GRV-2026-001001 assigned", body="Pipeline leakage complaint (C003) assigned to Water Supply Department.")

    if not db.scalar(select(PolicyConfig).limit(1)):
        policies = [
            ("confidence_threshold", "Confidence threshold", "0.75", "Cases below this score wait for human review.", False),
            ("auto_close_sensitive", "Auto-close sensitive cases", "false", "Sensitive grievances are never closed by the system.", True),
            ("auto_reject_enabled", "Automatic rejection", "false", "The platform cannot reject a citizen grievance automatically.", True),
            ("legal_liability_enabled", "Legal liability decisions", "false", "AI must not decide legal liability.", True),
        ]
        for key, label, value, description, locked in policies:
            db.add(PolicyConfig(key=key, label=label, value=value, description=description, locked=locked))

    db.commit()
