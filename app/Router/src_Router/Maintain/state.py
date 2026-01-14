from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock


@dataclass
class TaskState:
    lock: Lock = field(default_factory=Lock)
    data: dict = field(default_factory=dict)

    def mark(self, name: str, status: str, detail: dict | None = None) -> None:
        with self.lock:
            payload = {
                "status": status,
                "updated_at": datetime.utcnow().isoformat(),
            }
            if detail:
                payload.update(detail)
            self.data[name] = payload

    def snapshot(self) -> dict:
        with self.lock:
            return dict(self.data)
