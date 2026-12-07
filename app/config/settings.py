from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str

    DEFAULT_TIMEZONE: str = "Asia/Kolkata"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    POLLINATIONS_API_KEY: str
    LLM_BASE_URL: str = "https://gen.pollinations.ai/v1"
    LLM_MODEL: str = "openai/gpt-5.4-nano"

    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str

    GOOGLE_REDIRECT_URI: str = (
        "http://localhost:8000/api/integrations/gmail/callback"
    )

    TOKEN_ENCRYPTION_KEY: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
