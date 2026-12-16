"""Bounded private memory, isolated by authenticated account ID."""
import re
from auth import valid_username

MAX_FACTS = 40
MAX_FACT_CHARS = 500
MAX_CONTEXT_FACTS = 5
_WORDS = re.compile(r"[^\W_]+", re.UNICODE)
_STOP = set("a an the and or of in to for on at is am are i my me you your what do can how it this that".split())


def terms(text):
    return {word for word in _WORDS.findall(text.casefold()) if len(word) > 1 and word not in _STOP}


def select_context(query, memories, limit=MAX_CONTEXT_FACTS):
    """Return only records with lexical overlap, preferring newer entries on ties."""
    query_terms = terms(query)
    if not query_terms:
        return []
    candidates = []
    for i, fact in enumerate(memories):
        if not isinstance(fact, str):
            continue
        overlap = len(query_terms & terms(fact))
        if overlap:
            candidates.append((overlap, i, fact[:MAX_FACT_CHARS]))
    candidates.sort(reverse=True)
    return [fact for _, _, fact in candidates[:max(0, min(limit, MAX_CONTEXT_FACTS))]]


class MongoMemoryStore:
    def __init__(self, collection):
        self.collection = collection

    @staticmethod
    def _key(username):
        if not valid_username(username):
            raise ValueError("Invalid authenticated username.")
        return {"_id": username}

    def list(self, username):
        record = self.collection.find_one(self._key(username), {"facts": 1})
        values = record.get("facts", []) if record else []
        return [fact for fact in values[-MAX_FACTS:] if isinstance(fact, str)]

    def add(self, username, fact):
        key = self._key(username)
        fact = fact.strip()
        if not 1 <= len(fact) <= MAX_FACT_CHARS:
            raise ValueError(f"Saved facts must be 1–{MAX_FACT_CHARS} characters.")
        # Atomic, bounded update. Unique MongoDB _id prevents duplicate account documents.
        self.collection.update_one(key, {"$push": {"facts": {"$each": [fact], "$slice": -MAX_FACTS}}}, upsert=True)

    def clear(self, username):
        self.collection.delete_one(self._key(username))


def connect_store(uri):
    from pymongo import MongoClient
    from pymongo.server_api import ServerApi
    client = MongoClient(uri, server_api=ServerApi("1"), serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except Exception:
        client.close()
        raise RuntimeError("Unable to connect to the configured MongoDB service.") from None
    # Do not import old unverified username records.
    return client, MongoMemoryStore(client["personal_memory"]["authenticated_memory_v2"])
