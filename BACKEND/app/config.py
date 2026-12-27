from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", env_ignore_empty=True
    )
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "codelens"
    mysql_user: str = "codelens"
    mysql_password: SecretStr = SecretStr("")
    mysql_socket: str = ""
    frontend_origin: str = "http://127.0.0.1:5187"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    embedding_provider: Literal["local", "gemini"] = "local"
    embedding_model: str = "gemini-embedding-2"
    upload_dir: Path = Path("storage/uploads")
    repository_dir: Path = Path("storage/repositories")
    chroma_persist_dir: Path = Path("storage/chroma")
    extra_ignored: str = ""

    @property
    def url(self) -> URL:
        query = {"charset": "utf8mb4"}
        if self.mysql_socket:
            query["unix_socket"] = self.mysql_socket
        return URL.create(
            "mysql+pymysql",
            self.mysql_user,
            self.mysql_password.get_secret_value(),
            self.mysql_host,
            self.mysql_port,
            self.mysql_database,
            query=query,
        )


settings = Settings()
