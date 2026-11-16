try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        app_name: str = "YouTube Clipping Factory"
        database_path: str = "data/factory.sqlite3"
        output_dir: str = "output"
        worker_poll_seconds: int = 5
        min_clip_seconds: int = 30
        preferred_max_clip_seconds: int = 45
        max_clip_seconds: int = 180
        default_clips_per_source: int = 8
        default_editing_style: str = "automatic"
        default_caption_style: str = "animated"
        default_branding: str = "subtle"
        app_username: str = ""
        app_password: str = ""
        allow_insecure_local: bool = False
        obs_ingest_server_url: str = ""
        public_rtmp_url: str = ""

        model_config = SettingsConfigDict(env_file=".env", extra="ignore")

except ImportError:
    # Compatibility path for the temporary Python 3.8 / Windows 7 setup.
    from pydantic import BaseSettings

    class Settings(BaseSettings):
        app_name: str = "YouTube Clipping Factory"
        database_path: str = "data/factory.sqlite3"
        output_dir: str = "output"
        worker_poll_seconds: int = 5
        min_clip_seconds: int = 30
        preferred_max_clip_seconds: int = 45
        max_clip_seconds: int = 180
        default_clips_per_source: int = 8
        default_editing_style: str = "automatic"
        default_caption_style: str = "animated"
        default_branding: str = "subtle"
        app_username: str = ""
        app_password: str = ""
        allow_insecure_local: bool = False
        obs_ingest_server_url: str = ""
        public_rtmp_url: str = ""

        class Config:
            env_file = ".env"
            extra = "ignore"

settings = Settings()
