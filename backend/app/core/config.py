from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), extra="ignore")

    app_name: str = "Grievance360 AI"
    environment: str = "development"
    demo_mode: bool = True
    secret_key: str = "dev-only-change-me"
    jwt_secret_key: str = ""
    access_token_minutes: int = 60 * 12
    database_url: str = f"sqlite:///{(ROOT / 'backend' / 'grievance360.db').as_posix()}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_origin: str = ""
    upload_dir: str = str(ROOT / "data" / "uploads")
    raw_data_dir: str = str(ROOT / "data" / "raw")
    processed_data_dir: str = str(ROOT / "data" / "processed")

    # Gemini LLM configuration (server-side only, never exposed to frontend)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Optional OpenAI / ChatGPT fallback (server-side only)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Langfuse observability configuration (optional; local redacted AgentTrace always active)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Agentic policy & duplicate thresholds
    confidence_threshold: float = 0.75
    duplicate_threshold: float = 0.62

    # Optional external adapters (mock mode remains default when blank)
    webhook_target_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@grievance360.in"

    # Official Meta WhatsApp Business Platform Cloud API (server-side only)
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_business_account_id: str = ""
    whatsapp_verify_token: str = ""
    meta_app_secret: str = ""
    whatsapp_api_version: str = "v21.0"
    whatsapp_enabled: bool = False
    whatsapp_business_number: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        items = [item.strip().rstrip("/") for item in self.cors_origins.split(",") if item.strip()]
        if self.frontend_origin.strip():
            fo = self.frontend_origin.strip().rstrip("/")
            if fo not in items:
                items.append(fo)
        return items

    @property
    def effective_secret_key(self) -> str:
        if self.jwt_secret_key.strip() and self.secret_key == "dev-only-change-me":
            return self.jwt_secret_key.strip()
        return self.secret_key

    @property
    def database_url_normalized(self) -> str:
        url = (self.database_url or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key.strip() and self.langfuse_secret_key.strip())

    @property
    def whatsapp_configured(self) -> bool:
        return bool(
            self.whatsapp_access_token.strip()
            and self.whatsapp_phone_number_id.strip()
            and self.whatsapp_verify_token.strip()
        )


settings = Settings()
