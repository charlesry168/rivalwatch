from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Monitor:
    id: int
    user_id: int
    name: str
    url: str
    check_interval_hours: int = 24
    webhook_url: Optional[str] = None
    active: bool = True
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class Change:
    id: int
    monitor_id: int
    detected_at: str
    old_content_hash: str
    new_content_hash: str
    diff_snippet: str
    ai_summary: Optional[str] = None
    notified: bool = False


@dataclass
class User:
    id: int
    email: str
    plan: str  # "free" | "starter" | "pro"
    stripe_customer_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
