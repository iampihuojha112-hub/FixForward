from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_jwt_secret: str = ""
    cors_origins: str = "http://localhost:3000"
    llm_provider: str = "none"   # anthropic | openai_compatible | none
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    embedding_model: str = "intfloat/multilingual-e5-small"
    cv_model_path: str = ""
    cv_model_version: str = ""
    max_upload_mb: int = 10
    supabase_service_role_key: str = ""   # OPTIONAL, server-side only: lets the system analyse new reports for duplicates at submission
    ocr_enabled: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
