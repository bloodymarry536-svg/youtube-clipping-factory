from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "YouTube Clipping Factory"
    database_path: str = "data/factory.sqlite3"
    output_dir: str = "output"
    media_intake_dir: str = "intake"
    max_source_bytes: int = 8589934592
    render_width: int = 1080
    render_height: int = 1920
    youtube_default_visibility: str = "public"
    youtube_oauth_client_id: str = ""
    youtube_oauth_client_secret: str = ""
    youtube_refresh_token: str = ""
    youtube_expected_channel_id: str = ""
    cloudflare_d1_account_id: str = ""
    cloudflare_d1_database_id: str = ""
    cloudflare_d1_api_token: str = ""
    youtube_upload_enabled: bool = False
    youtube_daily_upload_limit: int = 5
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

settings = Settings()
