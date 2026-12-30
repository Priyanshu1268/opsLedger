"""Conversation memory interface (TODO)."""

class ConversationMemory:
    def __init__(self):
        self._messages = {}

    def add(self, conversation_id: str, role: str, content: str) -> None:
        self._messages.setdefault(conversation_id, []).append(
            {"role": role, "content": content}
        )

    def get(self, conversation_id: str) -> list[dict]:
        return self._messages.get(conversation_id, [])
