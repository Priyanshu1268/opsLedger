"""Coordinate retrieval, policy checks, and tool execution.

Keep deterministic business rules in backend code, not in the LLM.
"""

def handle_message(message: str, conversation_id: str | None = None) -> dict:
    # TODO: add multi-turn agent workflow and safe tool routing.
    return {"status": "not_implemented", "message": message}
