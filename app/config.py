"""The application's settings, read from the environment (or a ``.env`` file)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment variables; each attribute matches the same name in capitals."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True)

    environment: Literal["development", "production", "test"] = "development"

    # --- Analysis ---
    # "auto": Claude when it answers, else Gemini (when GEMINI_API_KEY is set),
    # else the breakdown read from Wiktionary's templates alone.
    # "claude" / "gemini": that model only, its errors reported to the user.
    # "wiktionary": never call a model (no keys or credits needed).
    analyzer: Literal["auto", "claude", "gemini", "wiktionary"] = "auto"
    # auto: after a model fails for lack of credentials or credits or an outage,
    # how long to skip it (Claude and Gemini alike). A rate-limited model is
    # skipped only for the wait its API asks for, or a minute.
    claude_retry_seconds: int = Field(600, ge=0)

    # --- Claude ---
    # ANTHROPIC_API_KEY from the environment or .env. Unset, the SDK finds
    # credentials itself (e.g. an `ant auth login` profile).
    anthropic_api_key: SecretStr | None = None
    claude_model: str = "claude-opus-5-5"
    # Thinking depth. "medium" keeps answers quick; raise it for harder words.
    claude_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    claude_max_tokens: int = Field(16000, ge=1024)
    # Opt-in server-side retry on another model when a request is declined.
    # Only some models support it: set to false for a model that doesn't.
    claude_fallbacks: bool = True

    # --- Gemini (Google; its API has a free tier) ---
    # A key from https://aistudio.google.com (Get API key). Unset: Gemini is not used.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.8-flash"
    # "low" (default: reading the templates needs little reasoning, and less
    # thinking answers sooner), "medium", "high", or "default" for the model's own.
    gemini_thinking_level: Literal["default", "low", "medium", "high"] = "low"
    gemini_max_tokens: int = Field(16000, ge=1024)
    gemini_timeout_seconds: float = 90.0

    # --- Public address ---
    # Where the site is served, for canonical links, the sitemap and social cards.
    public_url: str = "https://unearth.erickdonado.com"

    # --- Wiktionary ---
    # Wikimedia asks API clients to identify themselves; add a contact URL or
    # email for a public deployment (https://meta.wikimedia.org/wiki/User-Agent_policy).
    wiktionary_user_agent: str = "unearth/0.1 (educational etymology tool)"
    wiktionary_timeout_seconds: float = 10.0
    # Characters of each Wiktionary extract passed to Claude.
    source_max_chars: int = Field(4000, ge=500)

    # --- Limits ---
    max_input_chars: int = Field(200, ge=10)
    max_words: int = Field(8, ge=1)  # content words analysed per request
    cache_ttl_seconds: int = 7 * 24 * 3600
    cache_max_entries: int = 5000
    # Postgres for the models' cards, kept across restarts (e.g. a free Neon
    # database). Unset, the cards live in memory only.
    database_url: SecretStr | None = None
    store_ttl_days: int = Field(180, ge=1)  # a stored card older than this is analysed again
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 20  # analyses per IP...
    rate_limit_window_seconds: int = 600  # ...per window
    # Cost and quota guard: requests sent to a model (Claude, then Gemini if it fails)
    # per UTC day, for the whole server. 0 = no cap.
    daily_llm_calls: int = Field(500, ge=0)
    # Analyses per IP in any 24 hours, so one client can't spend everyone's budget.
    daily_requests_per_ip: int = Field(100, ge=1)
    # Proxies in front of the app that append to X-Forwarded-For (Render: 1).
    # The client IP is the entry that many places from the right. Unset: 1
    # when ENVIRONMENT=production, else 0 (use the TCP peer).
    trusted_proxy_hops: int | None = Field(None, ge=0)

    @property
    def proxy_hops(self) -> int:
        """TRUSTED_PROXY_HOPS, or its default for the current environment."""
        if self.trusted_proxy_hops is not None:
            return self.trusted_proxy_hops
        return 1 if self.environment == "production" else 0


@lru_cache
def get_settings() -> Settings:
    """The settings, read once."""
    return Settings()


settings = get_settings()
