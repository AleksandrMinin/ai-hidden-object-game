from __future__ import annotations

import re

from fastapi import HTTPException


USERNAME_RE = re.compile(r"^[a-zA-Z0-9_-]{3,24}$")


def normalize_username(username: str) -> str:
    value = username.strip().lower()
    if not USERNAME_RE.match(value):
        raise HTTPException(status_code=400, detail="Username must be 3-24 chars: letters, numbers, _ or -")
    return value
