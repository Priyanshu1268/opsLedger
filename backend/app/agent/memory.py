from typing import Dict, Optional

_SESSIONS: Dict[str, dict] = {}


def get_session(session_id: str) -> dict:
    if session_id not in _SESSIONS:
        _SESSIONS[session_id] = {
            "active_order_id": None,
            "history": [],
        }
    return _SESSIONS[session_id]


def set_active_order(session_id: str, order_id: str) -> None:
    get_session(session_id)["active_order_id"] = order_id


def get_active_order(session_id: str) -> Optional[str]:
    return get_session(session_id).get("active_order_id")


def append_message(session_id: str, role: str, content: str) -> None:
    session = get_session(session_id)
    session["history"].append({"role": role, "content": content})
    if len(session["history"]) > 20:
        session["history"] = session["history"][-20:]


def clear_session(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)