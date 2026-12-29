"""Integration tests against the REAL official HackFusion 4.0 V2, V3, V4 policy packs."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models import DynamicFieldDef, GrievanceCategory, LocalRule, User
from app.services.policy_pack_loader import (
    apply_official_policy_pack,
    evaluate_policy_cases,
    inspect_available_packs,
    resolve_effective_policy,
    validate_answers_against_active_schema,
)


@pytest.fixture()
def isolated_db():
    """Fresh in-memory SQLite DB so V1->V2->V3->V4 sequence is verified deterministically."""
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db = Session()
    admin = User(
        full_name="Pack Admin",
        email="packadmin@test.local",
        mobile="9000000099",
        password_hash="hashed",
        role="ADMIN",
        is_active=True,
        is_verified=True,
    )
    db.add(admin)
    db.commit()
    try:
        yield db, admin
    finally:
        db.close()
        eng.dispose()


def test_real_v2_v3_v4_packs_present_and_complete(isolated_db):
    db, _ = isolated_db
    packs = inspect_available_packs(db)
    assert len(packs) == 3
    for p in packs:
        assert p["available"] is True
        assert p["counts"]["policy_cases.csv"] == 8000


def test_official_v2_v3_v4_strict_order_idempotency_constraints_and_eval(isolated_db):
    db, admin = isolated_db

    # 1. Out-of-order V3 before V2 MUST be rejected
    bad = apply_official_policy_pack(db, version_label="V3", actor=admin)
    assert bad["status"] == "REJECTED"
    assert "Out-of-order" in bad["error"]

    # 2. Apply REAL V2 pack
    r2 = apply_official_policy_pack(db, version_label="V2", actor=admin)
    assert r2["status"] == "APPLIED"
    assert r2["departments_upserted"] == 28
    assert r2["categories_upserted"] == 40
    assert r2["fields_upserted"] == 4

    # Idempotency check: V2 twice = ALREADY_APPLIED
    r2_dup = apply_official_policy_pack(db, version_label="V2", actor=admin)
    assert r2_dup["status"] == "ALREADY_APPLIED"
    assert r2_dup["idempotent"] is True

    # Taluka local rule override check (C001 in Hadgaon => require_review=True, sla_days=3)
    eff_hadgaon = resolve_effective_policy(db, category_code="C001", taluka="Hadgaon")
    assert eff_hadgaon["local_rule_applied"] is True
    assert eff_hadgaon["sla_days"] == 3
    assert eff_hadgaon["requires_human_review"] is True

    # In V2, affected_sites=250 is VALID (range 1..500)
    v2_val = validate_answers_against_active_schema(db, category_code="C001", answers={"landmark": "Bus Stand", "affected_sites": 250})
    assert v2_val["valid"] is True

    # Evaluate real V2 policy_cases.csv (8,000 rows)
    eval_v2 = evaluate_policy_cases(db, version_label="V2", limit=8000)
    assert eval_v2["evaluated"] == 8000
    assert eval_v2["new_count"] + eval_v2["open_count"] == 8000
    assert eval_v2["local_rule_overrides_applied"] > 0

    # 3. Apply REAL V3 pack
    r3 = apply_official_policy_pack(db, version_label="V3", actor=admin)
    assert r3["status"] == "APPLIED"
    assert r3["categories_upserted"] == 50
    assert r3["fields_upserted"] == 6
    c001_v3 = db.query(GrievanceCategory).filter_by(code="C001").first()
    assert c001_v3.evidence_mode == "before_after"

    # 4. Apply REAL V4 pack
    r4 = apply_official_policy_pack(db, version_label="V4", actor=admin)
    assert r4["status"] == "APPLIED"
    assert r4["categories_upserted"] == 60
    assert r4["fields_upserted"] == 8
    c001_v4 = db.query(GrievanceCategory).filter_by(code="C001").first()
    assert c001_v4.escalation_hours_expr == "12|6"

    # Safety invariant: sensitive category C060 MUST NEVER allow auto-resolution
    c060 = db.query(GrievanceCategory).filter_by(code="C060").first()
    assert c060.is_sensitive is True
    assert c060.auto_resolution_allowed is False

    # Constraint tightening check: in V4 affected_sites=250 is now INVALID (1..100)!
    v4_val = validate_answers_against_active_schema(
        db,
        category_code="C001",
        answers={"landmark": "Bus Stand", "access_blocked": True, "days_seen": 5, "affected_sites": 250},
    )
    assert v4_val["valid"] is False
    assert any("1..100" in item["error"] for item in v4_val["invalid_fields"])
