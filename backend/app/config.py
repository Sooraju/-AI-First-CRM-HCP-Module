from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://hcp:hcp@localhost:5432/hcp_crm"
    groq_api_key: str = ""
    groq_model: str = "qwen/qwen3.6-27b"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
