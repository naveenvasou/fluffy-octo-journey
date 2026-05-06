from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "TallySync"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "sqlite:///./tallysync.db"

    # Anthropic
    ANTHROPIC_API_KEY: str
    PARSE_MODEL: str = "claude-haiku-4-5-20251001"
    REVIEW_MODEL: str = "claude-sonnet-4-6"

    # WhatsApp Business API
    WHATSAPP_VERIFY_TOKEN: str = "tallysync_verify_token"
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_API_VERSION: str = "v21.0"

    # Vector Store
    CHROMA_PERSIST_DIR: str = "./chroma_db"

    # Matching
    MATCH_CONFIDENCE_THRESHOLD: float = 0.75
    MATCH_TOP_K: int = 5

    # Tally
    TALLY_COMPANY_NAME: str = ""
    TALLY_HOST: Optional[str] = None  # If set, push directly to Tally HTTP server
    TALLY_PORT: int = 9000

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
