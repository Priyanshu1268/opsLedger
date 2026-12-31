import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DOCUMENTS_DIR = PROJECT_ROOT / "documents"

APP_NAME = os.getenv("APP_NAME", "OpsLedger API")
APP_ENV = os.getenv("APP_ENV", "development")
APP_VERSION = os.getenv("APP_VERSION", "2.0.0")

_DEFAULT_SQLITE = f"sqlite:///{(BACKEND_DIR / 'opsledger.db').as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL", _DEFAULT_SQLITE)

# Normalize Render/Railway postgres:// URLs for SQLAlchemy 2.x
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# LLM configuration (optional — core business rules NEVER depend on LLM)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "deterministic").lower()  # deterministic | ollama | openai
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Agent safety limits
MAX_AGENT_STEPS = int(os.getenv("MAX_AGENT_STEPS", "6"))
MAX_RETRY_ATTEMPTS = int(os.getenv("MAX_RETRY_ATTEMPTS", "3"))
RETRY_BASE_DELAY_SEC = float(os.getenv("RETRY_BASE_DELAY_SEC", "0.15"))
CHAOS_MODE_DEFAULT = os.getenv("CHAOS_MODE_DEFAULT", "false").lower() == "true"

# CORS configuration
_RAW_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ORIGINS = [o.strip() for o in _RAW_ORIGINS.split(",") if o.strip()]

# Reference date used for policy evaluation so seeded demo scenarios stay deterministic
POLICY_REFERENCE_DATE = os.getenv("POLICY_REFERENCE_DATE", "2026-12-31")
