"""Shared helpers: atomic JSON files, slugs and a persistent paid-call budget."""
import json
import re
from pathlib import Path

from gastronomy_v4_sources import loose


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def slugify(*parts):
    return re.sub(r"[\W_]+", "-", loose(" ".join(str(p) for p in parts))).strip("-") or "destination"


class BudgetExhausted(RuntimeError):
    """Raised before a paid request would exceed the city's ceiling."""


class Budget:
    """Counts paid requests on disk before they are sent, so failures count too.

    The ledger survives reruns: a city never spends more than `limit` paid
    requests in total, however many times the bot is resumed. Raising the limit
    on a later run is allowed and recorded.
    """

    def __init__(self, path, limit):
        if type(limit) is not int or limit < 0:
            raise ValueError("Budget limit must be a nonnegative integer")
        self.path = Path(path)
        data = load_json(self.path, {"spent": 0, "by_stage": {}})
        if type(data.get("spent")) is not int or data["spent"] < 0:
            raise ValueError("Invalid budget ledger")
        data["limit"] = limit
        self.data = data
        save_json(self.path, self.data)

    @property
    def spent(self):
        return self.data["spent"]

    @property
    def remaining(self):
        return max(0, self.data["limit"] - self.data["spent"])

    def charge(self, stage):
        if self.remaining <= 0:
            raise BudgetExhausted(f"Paid budget reached ({self.data['limit']} requests)")
        self.data["spent"] += 1
        self.data["by_stage"][stage] = self.data["by_stage"].get(stage, 0) + 1
        save_json(self.path, self.data)

    def wrap(self, transport, stage):
        def guarded(payload):
            self.charge(stage)
            return transport(payload)
        return guarded
