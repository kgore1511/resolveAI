from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "resolveAI"
    debug: bool = True
    database_url: str
    qdrant_url: str
    qdrant_api_key: str
    llm_provider: str = "groq"
    llm_model: str
    gemini_api_key: str | None = None
    groq_api_key: str | None = None

    def get_llm_api_key(self) -> str:
        provider_keys = {
            "gemini": ("GEMINI_API_KEY", self.gemini_api_key),
            "groq": ("GROQ_API_KEY", self.groq_api_key),
        }
        provider_config = provider_keys.get(self.llm_provider.lower())
        if provider_config is None:
            raise ValueError(f"Unsupported LLM_PROVIDER: {self.llm_provider}")

        key_name, api_key = provider_config
        if not api_key:
            raise ValueError(
                f"{key_name} is required for LLM_PROVIDER={self.llm_provider}"
            )
        return api_key

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
