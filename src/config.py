from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ACCESS_TOKEN: str = Field(...)
    API_TOKEN: str = Field(...)
    EXTERNAL_API_BASE_URL: str = Field("https://api.hubapi.com/crm/v3/objects/contacts")
    LOG_LEVEL: str = Field("INFO")
    HTTP_TIMEOUT_SECONDS: int = Field(10)

    class Config:
        env_file = ".env"


settings = Settings()
