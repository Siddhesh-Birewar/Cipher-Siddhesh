"""Application configuration loaded from environment variables."""

import secrets
from functools import lru_cache
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings. Secrets are wrapped in SecretStr."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # Telegram settings
    telegram_bot_token: SecretStr | None = Field(default=None)
    telegram_bot_username: str = Field(default="")
    telegram_webhook_secret: SecretStr | None = Field(default=None)
    telegram_mode: Literal["polling", "webhook"] = Field(default="polling")
    telegram_api_base_url: str = Field(default="https://api.telegram.org")
    telegram_poll_timeout: int = Field(default=20, ge=1, le=50)

    # WhatsApp Cloud API settings (official Meta Graph API)
    whatsapp_enabled: bool = Field(default=False)
    whatsapp_graph_api_version: str = Field(default="v27.0")
    whatsapp_access_token: SecretStr | None = Field(default=None)
    whatsapp_phone_number_id: str = Field(default="")
    whatsapp_business_account_id: str = Field(default="")
    whatsapp_app_id: str = Field(default="")
    whatsapp_app_secret: SecretStr | None = Field(default=None)
    whatsapp_webhook_verify_token: SecretStr | None = Field(default=None)
    whatsapp_webhook_public_url: str = Field(default="")
    whatsapp_max_media_bytes: int = Field(default=22 * 1024 * 1024, ge=1024)
    whatsapp_request_timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    whatsapp_max_retries: int = Field(default=3, ge=0, le=10)
    whatsapp_max_concurrency: int = Field(default=2, ge=1, le=10)

    # Database & storage
    database_url: str = Field(default="sqlite+aiosqlite:///./cipher.db")
    auto_create_tables: bool | None = Field(default=None)
    supabase_url: str | None = Field(default=None)
    supabase_publishable_key: str | None = Field(default=None)
    supabase_secret_key: SecretStr | None = Field(default=None)
    storage_backend: Literal["local", "supabase"] = Field(default="local")
    supabase_storage_bucket: str = Field(default="cipher-evidence")
    supabase_storage_private: bool = Field(default=True)

    media_storage_dir: str = Field(default="./storage/media")
    evidence_storage_dir: str = Field(default="./storage/private_evidence")
    case_memory_backend: Literal["pgvector", "local"] = Field(default="pgvector")
    case_memory_local_db_path: str = Field(default="./local_data/case_memory_local.sqlite3")
    evidence_signing_secret: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32))
    )
    max_media_size_bytes: int = Field(default=20 * 1024 * 1024, ge=1024)

    # Taxonomy & classification
    taxonomy_dir: str = Field(default="./Data/Data/real_world/v1/taxonomy")
    reports_dir: str = Field(default="./reports/phase_0")
    taxonomy_version: str = Field(default="CIPHER-V1-UNCONFIGURED")

    # Primary MASTER orchestration runtime (compiled LangGraph StateGraph by default)
    master_runtime: str = Field(default="langgraph")

    # Authentication provider (local allowed ONLY in development/test; staging/production refuse it)
    auth_provider: Literal["supabase", "local"] = Field(default="supabase")
    local_auth_jwt_secret: SecretStr | None = Field(default=None)
    local_auth_access_ttl_seconds: int = Field(default=1800, ge=60, le=86400)
    local_auth_refresh_ttl_seconds: int = Field(default=7 * 86400, ge=300, le=30 * 86400)

    def is_local_auth_allowed(self) -> bool:
        """Return True only when local auth is explicitly enabled in development/test."""
        return self.auth_provider == "local" and self.app_env.strip().lower() in {"development", "test"}

    # Offline AI Runtime (Ollama Qwen3 8B + faster-whisper Small Multilingual)
    ai_provider: Literal["ollama"] = Field(default="ollama")
    ai_offline_only: bool = Field(default=True)
    ollama_base_url: str = Field(default="http://127.0.0.1:11434")
    ollama_chat_model: str = Field(default="qwen3:8b")
    ollama_embed_model: str = Field(default="nomic-embed-text:v1.5")
    ollama_ocr_model: str = Field(default="glm-ocr:latest")
    ollama_glm_model: str = Field(default="glm-4.7-flash")
    ollama_glm_enabled: bool = Field(default=False)
    offline_ai_enabled: bool = Field(default=True)
    ollama_num_ctx: int = Field(default=4096, ge=512, le=8192)
    ollama_num_parallel: int = Field(default=1, ge=1, le=2)
    ollama_keep_alive: str = Field(default="15m")
    ollama_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    ollama_timeout_seconds: float = Field(default=120.0, ge=0.0)

    whisper_model: str = Field(default="small")
    whisper_device: str = Field(default="cpu")
    whisper_compute_type: str = Field(default="int8")
    whisper_cpu_threads: int = Field(default=8, ge=1, le=16)
    whisper_batch_size: int = Field(default=1, ge=1, le=4)
    whisper_vad_filter: bool = Field(default=True)
    whisper_download_dir: str = Field(default="./models/whisper")
    whisper_language_mode: str = Field(default="auto")

    # Legacy / Test Portal Sarvam AI settings (isolated test portal only)
    test_intake_mode: bool = Field(default=False)
    voice_stt_provider: str = Field(default="whisper")
    voice_tts_provider: str = Field(default="none")
    sarvam_api_key: SecretStr | None = Field(default=None)
    sarvam_stt_api_key: SecretStr | None = Field(default=None)
    sarvam_llm_api_key: SecretStr | None = Field(default=None)
    sarvam_stt_model: str = Field(default="saaras:v4")
    sarvam_stt_mode: str = Field(default="transcribe")
    sarvam_llm_model: str = Field(default="sarvam-105b-conversations")
    sarvam_llm_api_version: Literal["v1", "v2"] = Field(default="v1")
    sarvam_llm_enabled: bool = Field(default=True)
    sarvam_llm_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    sarvam_llm_max_tokens: int = Field(default=1500, ge=100, le=4096)
    ollama_model: str = Field(default="qwen3:8b")

    # Security / rate limiting / CORS / proxy (Phase 2.12)
    rate_limit_per_minute: int = Field(default=30, ge=1)
    cors_allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:3010,http://127.0.0.1:3010"
    )
    trusted_proxy_hosts: str = Field(default="127.0.0.1")
    public_base_url: str | None = Field(default=None)

    # Gmail Citizen Intake Channel
    gmail_enabled: bool = Field(default=True)
    gmail_oauth_setup_only: bool = Field(default=False)
    gmail_intake_address: str = Field(default="thecoresapiens@gmail.com")
    gmail_client_id: str | None = Field(default=None)
    gmail_client_secret: SecretStr | None = Field(default=None)
    gmail_redirect_uri: str = Field(default="http://localhost:8010/api/v1/gmail/oauth/callback")
    gmail_scopes: str = Field(default="https://www.googleapis.com/auth/gmail.readonly")
    gmail_poll_interval_seconds: int = Field(default=60, ge=15, le=3600)
    gmail_max_results_per_sync: int = Field(default=25, ge=1, le=200)
    gmail_max_attachment_bytes: int = Field(default=20 * 1024 * 1024, ge=1024)
    gmail_token_encryption_key: SecretStr | None = Field(default=None)

    # n8n Core Grievance Processor Integration (Phase 2)
    n8n_enabled: bool = Field(default=False)
    n8n_service_token: SecretStr | None = Field(default=None)
    n8n_webhook_signing_secret: SecretStr | None = Field(default=None)
    n8n_hmac_max_skew_seconds: int = Field(default=300, ge=30, le=3600)
    n8n_max_request_bytes: int = Field(default=22 * 1024 * 1024, ge=65536)

    # Universal Evidence Processing Engine (Phase 2.7)
    evidence_extraction_enabled: bool = Field(default=True)
    evidence_extraction_pipeline_version: str = Field(default="v1", max_length=32)
    evidence_max_pdf_pages: int = Field(default=50, ge=1, le=500)
    evidence_max_image_pixels: int = Field(default=40_000_000, ge=100_000)
    evidence_max_image_dimension: int = Field(default=10_000, ge=256)
    evidence_max_audio_seconds: int = Field(default=600, ge=10)
    evidence_extraction_timeout_seconds: int = Field(default=120, ge=5)
    evidence_max_concurrent_jobs: int = Field(default=2, ge=1, le=8)
    evidence_max_retry_attempts: int = Field(default=3, ge=1, le=10)
    tesseract_cmd: str = Field(default="")
    tessdata_dir: str = Field(default="")
    clamd_host: str | None = Field(default=None)
    clamd_port: int = Field(default=3310, ge=1, le=65535)
    clamd_unix_socket: str | None = Field(default=None)

    # Centralized Failure Management & Recovery (Phase 2.9)
    failure_max_retry_attempts: int = Field(default=3, ge=1, le=10)
    failure_retry_delays_seconds: str = Field(default="30,120,600")
    failure_max_retry_delay_seconds: int = Field(default=1800, ge=30, le=86400)

    # Citizen Confirmation & Official Registration (Phase 2.11)
    confirmation_challenge_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    confirmation_max_attempts: int = Field(default=5, ge=1, le=20)

    # Citizen Portal Authentication & ALTCHA (Phase 4.1)
    altcha_hmac_key: SecretStr | None = Field(default=None)
    altcha_challenge_ttl_seconds: int = Field(default=300, ge=60, le=1800)
    altcha_max_number: int = Field(default=50000, ge=100, le=500000)
    portal_base_url: str = Field(default="http://127.0.0.1:8443")

    # Developer Observatory (Separate Read-Only Auth — Provisioned via Env Only)
    cipher_developer_username: str | None = Field(default=None)
    cipher_developer_password_hash: SecretStr | None = Field(default=None)
    cipher_developer_session_secret: SecretStr | None = Field(default=None)
    cipher_developer_session_ttl_seconds: int = Field(default=3600, ge=300, le=86400)
    cipher_developer_cookie_secure: bool | None = Field(default=None)

    # LangGraph PostgreSQL Checkpointer (kept distinct from authoritative grievance DB)
    checkpoint_database_url: SecretStr | None = Field(default=None)

    # Optional Observability / Tracing UI links (only surfaced when actually configured)
    langsmith_tracing: bool = Field(default=False)
    langsmith_endpoint: str = Field(default="https://api.smith.langchain.com")
    langsmith_project: str | None = Field(default=None)
    langsmith_api_key: SecretStr | None = Field(default=None)
    langsmith_agent_id: str | None = Field(default=None)
    langsmith_agent_environment: str | None = Field(default=None)
    langsmith_hide_inputs: bool = Field(default=True)
    langsmith_hide_outputs: bool = Field(default=True)
    langsmith_tracing_sampling_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    langsmith_ui_url: str | None = Field(default=None)

    @field_validator(
        "telegram_bot_token",
        "telegram_webhook_secret",
        "sarvam_api_key",
        "sarvam_stt_api_key",
        "sarvam_llm_api_key",
        "supabase_secret_key",
        "gmail_client_secret",
        "gmail_token_encryption_key",
        "gmail_client_id",
        "n8n_service_token",
        "n8n_webhook_signing_secret",
        "altcha_hmac_key",
        "cipher_developer_username",
        "cipher_developer_password_hash",
        "cipher_developer_session_secret",
        "checkpoint_database_url",
        "langsmith_project",
        "langsmith_api_key",
        "langsmith_agent_id",
        "langsmith_agent_environment",
        "langsmith_ui_url",
        "clamd_host",
        "clamd_unix_socket",
        mode="before",
    )
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: object) -> str:
        if isinstance(value, str):
            norm = value.strip().lower()
            if norm in {"development", "staging", "production", "test"}:
                return norm
            raise ValueError(
                f"Unsupported APP_ENV '{norm}'. Must be one of: development, staging, production, test."
            )
        raise ValueError("APP_ENV must be a string.")

    @field_validator("telegram_mode", mode="before")
    @classmethod
    def _normalize_mode(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("ollama_chat_model")
    @classmethod
    def _enforce_qwen3_8b(cls, value: str) -> str:
        if value.strip() != "qwen3:8b":
            raise ValueError("CIPHER offline runtime requires exact model 'qwen3:8b' only.")
        return "qwen3:8b"

    @field_validator("whisper_model")
    @classmethod
    def _enforce_whisper_small(cls, value: str) -> str:
        if value.strip() != "small":
            raise ValueError("CIPHER offline runtime requires multilingual 'small' Whisper model only.")
        return "small"

    def get_bot_token(self) -> str | None:
        """Return the raw bot token if configured, else None."""
        if self.telegram_bot_token is None:
            return None
        token = self.telegram_bot_token.get_secret_value().strip()
        return token or None

    def get_webhook_secret(self) -> str | None:
        """Return the raw webhook secret if configured, else None."""
        if self.telegram_webhook_secret is None:
            return None
        secret = self.telegram_webhook_secret.get_secret_value().strip()
        return secret or None

    def get_evidence_signing_secret(self) -> str:
        """Return the HMAC secret used for signed evidence URLs."""
        return self.evidence_signing_secret.get_secret_value()

    def get_supabase_secret_key(self) -> str | None:
        """Return the Supabase backend secret key if configured, else None."""
        if self.supabase_secret_key is None:
            return None
        val = self.supabase_secret_key.get_secret_value().strip()
        return val or None

    def get_sarvam_stt_key(self) -> str | None:
        for sec in (self.sarvam_stt_api_key, self.sarvam_api_key):
            if sec is not None:
                val = sec.get_secret_value().strip()
                if val:
                    return val
        return None

    def get_sarvam_llm_key(self) -> str | None:
        for sec in (self.sarvam_llm_api_key, self.sarvam_api_key):
            if sec is not None:
                val = sec.get_secret_value().strip()
                if val:
                    return val
        return None

    def get_gmail_client_secret(self) -> str | None:
        if self.gmail_client_secret is None:
            return None
        val = self.gmail_client_secret.get_secret_value().strip()
        return val or None

    def get_gmail_token_encryption_key(self) -> str | None:
        if self.gmail_token_encryption_key is None:
            return None
        val = self.gmail_token_encryption_key.get_secret_value().strip()
        return val or None

    def get_n8n_service_token(self) -> str | None:
        """Return the dedicated n8n service authentication token if configured, else None."""
        if self.n8n_service_token is None:
            return None
        val = self.n8n_service_token.get_secret_value().strip()
        return val or None

    def get_n8n_webhook_signing_secret(self) -> str | None:
        """Return the optional n8n HMAC request-signing secret if configured, else None."""
        if self.n8n_webhook_signing_secret is None:
            return None
        val = self.n8n_webhook_signing_secret.get_secret_value().strip()
        return val or None

    def get_altcha_hmac_key(self) -> str | None:
        """Return the server-side ALTCHA HMAC signing secret if configured, else None."""
        if self.altcha_hmac_key is None:
            return None
        val = self.altcha_hmac_key.get_secret_value().strip()
        return val or None

    def get_developer_username(self) -> str | None:
        """Return configured Developer Observatory username if set, else None."""
        if not self.cipher_developer_username:
            return None
        val = self.cipher_developer_username.strip()
        return val or None

    def get_developer_password_hash(self) -> str | None:
        """Return configured Developer Observatory Argon2id hash if set, else None."""
        if self.cipher_developer_password_hash is None:
            return None
        val = self.cipher_developer_password_hash.get_secret_value().strip()
        return val or None

    def get_developer_session_secret(self) -> str | None:
        """Return configured Developer Observatory session-signing secret if set, else None."""
        if self.cipher_developer_session_secret is None:
            return None
        val = self.cipher_developer_session_secret.get_secret_value().strip()
        return val or None

    def is_developer_observatory_configured(self) -> bool:
        """True only when username, Argon2id password hash, and session secret are all set."""
        username = self.get_developer_username()
        pw_hash = self.get_developer_password_hash()
        session_secret = self.get_developer_session_secret()
        return bool(
            username
            and pw_hash
            and pw_hash.startswith("$argon2id$")
            and session_secret
            and len(session_secret) >= 24
        )

    def get_cors_allowed_origins(self) -> list[str]:
        """Return parsed, non-empty CORS allowed origins."""
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    def _safe_db_host(self) -> str:
        if "://" not in self.database_url:
            return "unknown"
        if self.database_url.startswith("sqlite"):
            return "sqlite-local"
        return urlparse(self.database_url).hostname or "unknown"

    def _safe_supabase_host(self) -> str:
        if not self.supabase_url:
            return ""
        return urlparse(self.supabase_url).hostname or ""

    def validate_environment_separation(self) -> None:
        """Fail closed when dangerous staging/production environment combinations are detected."""
        env = self.app_env
        db_host = self._safe_db_host().lower()
        sb_host = self._safe_supabase_host().lower()
        gmail_addr = self.gmail_intake_address.strip().lower()
        tg_user = self.telegram_bot_username.strip().lower()
        origins = self.get_cors_allowed_origins()

        if env == "staging":
            if self.gmail_enabled and gmail_addr in {"thecoresapiens@gmail.com", "thecoresapi@gmail.com"}:
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=staging cannot poll production Gmail mailbox."
                )
            if tg_user == "@cipher_intake_bot":
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=staging cannot use production Telegram bot @CIPHER_Intake_Bot."
                )
            if "dzrbdwvvkeddxljbltzm" in db_host or "dzrbdwvvkeddxljbltzm" in sb_host:
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=staging cannot target unresolved/production Supabase project dzrbdwvvkeddxljbltzm."
                )

        if env == "production":
            if self.test_intake_mode:
                raise RuntimeError(
                    "Environment separation violation: TEST_INTAKE_MODE must be false in production."
                )
            if self.database_url.startswith("sqlite"):
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production cannot use SQLite."
                )
            if self.storage_backend != "supabase" or not self.supabase_storage_private:
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production requires private Supabase Storage."
                )
            if not self.supabase_url or not self.get_supabase_secret_key():
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production requires SUPABASE_URL and SUPABASE_SECRET_KEY."
                )
            if self.gmail_enabled and gmail_addr == "shubham392007@gmail.com":
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production cannot poll staging mailbox shubham392007@gmail.com."
                )
            if tg_user == "@cipher_staging_intake_bot":
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production cannot use staging Telegram bot."
                )
            if not origins or any(o == "*" for o in origins):
                raise RuntimeError(
                    "Environment separation violation: APP_ENV=production requires explicit non-wildcard CORS_ALLOWED_ORIGINS."
                )
            if self.n8n_enabled and (not self.get_n8n_service_token() or not self.get_n8n_webhook_signing_secret()):
                raise RuntimeError(
                    "Environment separation violation: N8N_ENABLED=true in production requires N8N_SERVICE_TOKEN and N8N_WEBHOOK_SIGNING_SECRET."
                )

    def non_secret_startup_summary(self) -> dict[str, object]:
        """Return a safe, secret-free startup environment summary."""
        return {
            "app_env": self.app_env,
            "db_target": self._safe_db_host(),
            "storage_backend": self.storage_backend,
            "storage_private": self.supabase_storage_private if self.storage_backend == "supabase" else True,
            "supabase_host": self._safe_supabase_host() or None,
            "n8n_enabled": self.n8n_enabled,
            "gmail_enabled": self.gmail_enabled,
            "gmail_mailbox": self.gmail_intake_address if self.gmail_enabled else None,
            "telegram_mode": self.telegram_mode,
            "telegram_bot_configured": bool(self.get_bot_token()),
            "whatsapp_enabled": self.whatsapp_enabled,
            "whatsapp_graph_api_version": self.whatsapp_graph_api_version,
            "whatsapp_configured": bool(self.whatsapp_access_token and self.whatsapp_phone_number_id),
            "cors_origins_count": len(self.get_cors_allowed_origins()),
            "test_intake_mode": self.test_intake_mode,
            "developer_observatory_configured": self.is_developer_observatory_configured(),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
