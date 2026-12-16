"""Application logic separated from Gradio and the external providers."""
from dataclasses import dataclass
from memory import MAX_FACT_CHARS, select_context

MAX_MESSAGE_CHARS = 4000
MAX_HISTORY_MESSAGES = 12
MAX_HISTORY_CHARS = 2000


@dataclass(frozen=True)
class ChatResult:
    reply: str
    memory_count: int
    saved: bool
    warning: str = ""


class ChatService:
    def __init__(self, accounts, memory, generator):
        self.accounts = accounts
        self.memory = memory
        self.generator = generator

    def identity(self, username):
        if not self.accounts.contains(username):
            raise PermissionError("Sign in to continue.")
        return username

    @staticmethod
    def bounded_history(history):
        if not isinstance(history, list):
            return []
        return [
            {"role": item["role"], "content": item["content"][:MAX_HISTORY_CHARS]}
            for item in history[-MAX_HISTORY_MESSAGES:]
            if isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str)
        ]

    def send(self, username, query, history, remember=False):
        owner = self.identity(username)
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= MAX_MESSAGE_CHARS:
            raise ValueError(f"Enter a message of 1–{MAX_MESSAGE_CHARS} characters.")
        query = query.strip()
        if remember and len(query) > MAX_FACT_CHARS:
            raise ValueError(f"To save a memory, keep the message under {MAX_FACT_CHARS} characters.")
        try:
            facts = self.memory.list(owner)
        except Exception:
            raise RuntimeError("Memory service is unavailable. Please try again.") from None
        retrieved = select_context(query, facts)
        answer = self.generator.generate(query, retrieved, self.bounded_history(history))
        saved = False
        warning = ""
        if remember:
            try:
                self.memory.add(owner, query)
                saved = True
            except Exception:
                warning = "Reply generated, but memory could not be saved."
        return ChatResult(answer, len(retrieved), saved, warning)

    def list_memory(self, username):
        try:
            return self.memory.list(self.identity(username))
        except PermissionError:
            raise
        except Exception:
            raise RuntimeError("Memory service is unavailable.") from None

    def clear_memory(self, username):
        owner = self.identity(username)
        try:
            self.memory.clear(owner)
        except Exception:
            raise RuntimeError("Memory could not be deleted. Please try again.") from None
