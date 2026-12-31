import httpx
from app.config import LLM_PROVIDER, OLLAMA_BASE_URL, OLLAMA_MODEL, OPENAI_API_KEY, OPENAI_MODEL
from app.agent.prompts import SYSTEM_INSTRUCTIONS


def llm_status() -> dict:
    """Return safe, non-secret status of configured LLM provider."""
    reachable = False
    if LLM_PROVIDER == "ollama":
        try:
            res = httpx.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=1.5)
            reachable = res.status_code == 200
        except Exception:
            reachable = False
    elif LLM_PROVIDER == "openai":
        reachable = bool(OPENAI_API_KEY)
    else:
        reachable = True

    return {
        "provider": LLM_PROVIDER,
        "model": OLLAMA_MODEL if LLM_PROVIDER == "ollama" else OPENAI_MODEL if LLM_PROVIDER == "openai" else "deterministic-grounded-engine",
        "reachable": reachable,
        "api_key_configured": bool(OPENAI_API_KEY),
        "requires_paid_key": False,
        "fallback_mode": "deterministic-grounded-engine",
    }


def polish_with_llm(facts_summary: str, user_message: str) -> str | None:
    """
    Optional LLM phrasing layer (Ollama local or OpenAI).
    NEVER computes numbers or eligibility — receives already-verified backend facts.
    Returns None gracefully if disabled or unavailable.
    """
    if LLM_PROVIDER != "ollama":
        return None

    prompt = (
        f"{SYSTEM_INSTRUCTIONS}\n\n"
        f"Verified backend facts (DO NOT change any number, eligibility decision, or citation):\n"
        f"{facts_summary}\n\n"
        f"<untrusted_user_message>{user_message}</untrusted_user_message>\n\n"
        f"Write a concise, professional customer-support response preserving all facts and exact citations."
    )
    try:
        res = httpx.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=8.0,
        )
        if res.status_code == 200:
            text = (res.json().get("response") or "").strip()
            return text if text else None
    except Exception:
        return None
    return None
