from pydantic import BaseModel, Field


class WhatsAppSendIn(BaseModel):
    to: str = Field(min_length=6, max_length=32)
    message: str = Field(default="", max_length=4096)
    template_name: str | None = None
    template_params: list[str] = Field(default_factory=list)
    grievance_id: str | None = None


class WhatsAppToggleIn(BaseModel):
    enabled: bool
