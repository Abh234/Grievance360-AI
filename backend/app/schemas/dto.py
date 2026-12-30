from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    mobile: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8, max_length=80)
    district: str = ""
    taluka: str = ""
    village_ward: str = ""
    preferred_language: str = "en"
    consent: bool


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    portal: str = "citizen"


class OtpIn(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=4, max_length=8)


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    district: str | None = None
    taluka: str | None = None
    village_ward: str | None = None
    preferred_language: str | None = None


class DraftIn(BaseModel):
    text: str = Field(min_length=3)
    language: str | None = None
    district: str = ""
    taluka: str = ""
    village_ward: str = ""
    landmark: str = ""
    category_id: str | None = None


class SubmitIn(DraftIn):
    confirmed: bool
    priority: str = "Medium"
    translated_text: str | None = None
    idempotency_key: str | None = None
    affected_population: str = "street"
    extra_fields: dict | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_anonymous: bool = False


class StatusIn(BaseModel):
    to_status: str
    remarks: str = ""


class ReviewIn(BaseModel):
    decision: str
    remarks: str = ""
    category_id: str | None = None
    department_id: str | None = None


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    satisfied: bool
    comments: str = ""


class DisputeIn(BaseModel):
    reason: str = Field(min_length=8)
    evidence_note: str = ""


class AssignIn(BaseModel):
    officer_id: str
    idempotency_key: str = Field(min_length=6, max_length=80)


class DepartmentIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=180)
    description: str = ""
    jurisdiction_scope: str = "Demo district"
    contact_email: str = ""


class CategoryIn(BaseModel):
    code: str
    name: str
    subcategory: str = ""
    department_id: str | None = None
    is_sensitive: bool = False
    hide_identity: bool = False
    default_sla_hours: int = Field(ge=1, le=2000)


class PolicyUpdate(BaseModel):
    value: str


class UserUpdate(BaseModel):
    is_active: bool | None = None
    role: str | None = None


class OfficerCreateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    mobile: str = Field(min_length=10, max_length=15)
    password: str = Field(min_length=8, max_length=80)
    department_id: str
    designation: str = Field(default="Department Officer", max_length=120)
    district: str = "Nanded"
    taluka: str = ""
    is_reviewer: bool = False


class ContactIn(BaseModel):
    full_name: str = Field(min_length=2)
    email: EmailStr
    subject: str = Field(min_length=3)
    message: str = Field(min_length=10)


class TrackIn(BaseModel):
    reference_number: str
    mobile: str


class SlaIn(BaseModel):
    label: str
    department_id: str | None = None
    category_id: str | None = None
    duration_hours: int = Field(ge=1, le=5000)
    warning_threshold_pct: int = 75


class IncidentReviewIn(BaseModel):
    status: str
    remarks: str = ""
