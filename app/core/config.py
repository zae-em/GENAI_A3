from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", env_prefix="ANCHOR_")
    database_url: str = f"sqlite:///{(ROOT / 'runtime' / 'anchor.db').as_posix()}"
    scheduler_database_url: str = f"sqlite:///{(ROOT / 'runtime' / 'scheduler.db').as_posix()}"
    runtime: str = "ollama"
    model_url: str = "http://127.0.0.1:11434"
    model: str = "anchor-qwen"
    tokenizer_path: str = str(ROOT / "models" / "qwen" / "tokenizer")
    quantization: str = "Q4_K_M"
    context_window: int = 8192
    max_output_tokens: int = 384
    model_timeout_seconds: float = 360
    memory_budget: int = 1024
    compact_threshold: int = 2500
    keep_last_turns: int = 4
    max_agent_steps: int = 4
    api_key: str = ""
    admin_key: str = ""
    allowed_web_users: str = "demo"
    demo_clock_enabled: bool = False
    api_url: str = "http://127.0.0.1:8000"
    tool_mode: str = "native"
    prompt_format: str = "official_chat"
    seed: int = 1
    shared_demo: bool = False
    external_actions_enabled: bool = False
    google_user_id: str = "demo"
    google_client_path: str = str(ROOT / "private/google/client.json")
    google_token_path: str = str(ROOT / "private/google/tokens.json")
    google_transport: Literal["oauth", "apps_script"] = "oauth"
    google_bridge_path: str = str(ROOT / "private/google/bridge.json")

    def permits_user(self, user_id: str) -> bool:
        return user_id in {x.strip() for x in self.allowed_web_users.split(",") if x.strip()}

@lru_cache
def get_settings() -> Settings:
    (ROOT / "runtime").mkdir(exist_ok=True)
    return Settings()
