from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    jwt_secret: str = "dev"
    cors_origins: str = "*"  # comma-separated, e.g. https://devtime.vercel.app

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        for p in ("postgresql://", "postgres://"):
            if url.startswith(p):
                return "postgresql+psycopg://" + url[len(p):]
        return url


settings = Settings()
