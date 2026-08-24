from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    asr_provider: str = "openai_whisper"
    whisper_model: str = "whisper-1"
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    max_upload_size_mb: int = 100
    audio_storage_dir: str = "data/audio"
    database_url: str = "sqlite:///data/app.db"
    local_whisper_model_size: str = "base"
    ollama_base_url: str = "http://localhost:11434/v1"

    @property
    def audio_storage_path(self) -> Path:
        path = Path(self.audio_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
