import asyncio
from collections import defaultdict
from typing import Any

# --- application state ---
# in prod: Postgres or a document store
_applications: dict[str, dict] = {}

# --- conversation history ---
# in prod: Redis with TTL keyed by application_id
_histories: dict[str, list] = {}

# --- per-application locks ---
# serializes concurrent requests for the same application
_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

# keep the most recent N messages to avoid exceeding the context window
HISTORY_WINDOW = 20


# Application

def init_application(
    application_id: str,
    applicant_name: str,
    unit_id: str,
    monthly_rent: float,
) -> str:
    _applications[application_id] = {
        "application_id": application_id,
        "applicant_name": applicant_name,
        "unit_id": unit_id,
        "monthly_rent": monthly_rent,
        "status": "pending",
        "verified": {
            "identity": False,
            "income": False,
            "employment": False,
        },
        "submitted_docs": [],
    }
    return application_id


def get_application(application_id: str) -> dict | None:
    return _applications.get(application_id)


def update_application(application_id: str, **kwargs: Any) -> None:
    app = _applications.get(application_id)
    if not app:
        raise KeyError(f"Application {application_id} not found")
    app.update(kwargs)


def add_submitted_doc(application_id: str, doc: dict) -> None:
    app = _applications.get(application_id)
    if not app:
        raise KeyError(f"Application {application_id} not found")
    app["submitted_docs"].append(doc)


def set_verified(application_id: str, doc_category: str) -> None:
    app = _applications.get(application_id)
    if not app:
        raise KeyError(f"Application {application_id} not found")
    app["verified"][doc_category] = True


def all_verified(application_id: str) -> bool:
    app = _applications.get(application_id)
    if not app:
        return False
    return all(app["verified"].values())


# Conversation history

def get_history(application_id: str) -> list:
    history = _histories.setdefault(application_id, [])
    if len(history) <= HISTORY_WINDOW:
        return history
    # trim oldest messages but always start on a user turn (API requires user first)
    trimmed = history[-HISTORY_WINDOW:]
    while trimmed and trimmed[0]["role"] != "user":
        trimmed = trimmed[1:]
    return trimmed


def append_history(application_id: str, message: dict) -> None:
    _histories.setdefault(application_id, []).append(message)


# Locks

def get_lock(application_id: str) -> asyncio.Lock:
    return _locks[application_id]


# Session cleanup

def clear_session(application_id: str) -> None:
    _histories.pop(application_id, None)
    _locks.pop(application_id, None)
