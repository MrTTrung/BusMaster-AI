"""Short reference codes for records shown in a Copilot conversation.

The model never sees UUIDs: every booking, trip, driver, vehicle or document
gets a code such as DH-01 or CH-02 that is stable within one conversation, so
follow-ups like "chuyến CH-02" or "đơn đó" can be resolved by the backend.
Codes map back to ids only on the server; a code from another conversation
or of another kind resolves to nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional
from uuid import UUID

PREFIX = {
    "booking": "DH",
    "trip": "CH",
    "driver": "TX",
    "vehicle": "XE",
    "document": "TL",
}
KIND_BY_PREFIX = {v: k for k, v in PREFIX.items()}
CODE = re.compile(r"\b(DH|CH|TX|XE|TL)-(\d{2,3})\b")


@dataclass
class RefRegistry:
    codes: dict[str, tuple[str, str]] = field(default_factory=dict)  # code -> (kind, id)
    labels: dict[str, str] = field(default_factory=dict)  # code -> display text (may hold names; never sent to the AI)
    hints: dict[str, str] = field(default_factory=dict)  # code -> prompt-safe description (no personal data)
    _by_id: dict[tuple[str, str], str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._by_id = {(kind, ident): code for code, (kind, ident) in self.codes.items()}

    def code(self, kind: str, ident, label: Optional[str] = None, hint: Optional[str] = None) -> str:
        key = (kind, str(ident))
        existing = self._by_id.get(key)
        if existing:
            if label:
                self.labels[existing] = label
            if hint:
                self.hints[existing] = hint
            return existing
        count = sum(1 for k, _ in self.codes.values() if k == kind) + 1
        code = f"{PREFIX[kind]}-{count:02d}"
        self.codes[code] = key
        self._by_id[key] = code
        if label:
            self.labels[code] = label
        if hint:
            self.hints[code] = hint
        return code

    def resolve(self, code: Optional[str], kind: str) -> Optional[str]:
        if not code:
            return None
        entry = self.codes.get(code.strip().upper())
        if entry is None or entry[0] != kind:
            return None
        return entry[1]

    def resolve_uuid(self, code: Optional[str], kind: str) -> Optional[UUID]:
        value = self.resolve(code, kind)
        try:
            return UUID(value) if value else None
        except ValueError:
            return None

    def known_for_prompt(self, limit: int = 40) -> list[str]:
        items = list(self.codes)[-limit:]
        return [f"{code}: {self.hints.get(code, KIND_BY_PREFIX[code[:2]])}" for code in items]

    def used_in(self, text: str) -> dict[str, str]:
        return {m.group(0): self.labels.get(m.group(0), "") for m in CODE.finditer(text) if m.group(0) in self.codes}

    def dump(self) -> dict:
        return {"codes": dict(self.codes), "labels": dict(self.labels), "hints": dict(self.hints)}

    @classmethod
    def load(cls, data: Optional[dict]) -> "RefRegistry":
        if not data:
            return cls()
        return cls(
            codes={k: tuple(v) for k, v in data.get("codes", {}).items()},
            labels=dict(data.get("labels", {})),
            hints=dict(data.get("hints", {})),
        )
