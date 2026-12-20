"""What a resume says about when a project was built and by whom. Plain code, evidence only, never scored.

Claimed dates and team words are read from the resume text near the project (claimed_from_text) and are never guessed: a
model's answer is kept only when the text supports it.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Optional


MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_POINT = rf"(?:{_MON}\s*'?(\d{{2,4}})|(\d{{1,2}})[/.-](\d{{4}})|(\d{{4}})[/.-](\d{{1,2}})\b|(\d{{4}}))"
_RANGE = re.compile(rf"{_POINT}\s*(?:-|–|—|to|until|till)\s*(?:(present|now|current|ongoing)|{_POINT})", re.IGNORECASE)
_SINGLE = re.compile(_POINT, re.IGNORECASE)
_SOLO = re.compile(r"\b(solo|individual(?:ly)?|personal project|by myself|on my own|single[- ]handed)", re.IGNORECASE)
_TEAM = re.compile(r"\b(team|group|collaborat\w*|with \d+ others|co-?built)\b", re.IGNORECASE)
_TEAM_SIZE = re.compile(r"\bteam of (\d{1,2})\b|\b(\d{1,2})[- ](?:member|person|people)\b", re.IGNORECASE)


def _point(groups: tuple) -> Optional[str]:
    """'YYYY-MM' or 'YYYY' from one matched date; None when the year is not plausible."""
    mon, y1, m2, y2, y3, m3, y4 = groups
    if mon:
        year, month = int(y1) + (2000 if len(y1) == 2 else 0), MONTHS[mon.lower()[:3]]
    elif y2:
        year, month = int(y2), int(m2)
    elif y3:
        year, month = int(y3), int(m3)
    else:
        year, month = int(y4), 0
    if not 1990 <= year <= 2100 or month > 12:
        return None
    return f"{year:04d}-{month:02d}" if month else f"{year:04d}"


def parse_dates(text: str) -> tuple[Optional[str], Optional[str]]:
    """The first date range (or single date) in the text: ('2026-01', '2026-03'), ('2025', 'present'), …, or (None, None)."""
    m = _RANGE.search(text or "")
    if m:
        g = m.groups()
        start = _point(g[:7])
        end = "present" if g[7] else _point(g[8:15])
        if start:
            return start, end
    m = _SINGLE.search(text or "")
    if m:
        p = _point(m.groups())
        return p, p
    return None, None


def claimed_from_text(text: str, model: Mapping[str, Any]) -> dict[str, Any]:
    """Claimed dates, team and role for one project. The text decides; the model's answer only fills a gap the text
    supports (its year must appear in the text, its role words must appear in the text)."""
    start, end = parse_dates(text)
    lowered = (text or "").lower()
    if not start and model.get("claimed_start"):
        s = str(model["claimed_start"])
        if s[:4].isdigit() and s[:4] in lowered:
            start, e = str(model["claimed_start"]), str(model.get("claimed_end") or "")
            end = e if e == "present" or (e[:4].isdigit() and e[:4] in lowered) else None
    team = "solo" if _SOLO.search(text or "") else "team" if _TEAM.search(text or "") else None
    size_m = _TEAM_SIZE.search(text or "")
    size = int(next(g for g in size_m.groups() if g)) if size_m else None
    if size and size > 1:
        team = "team"
    role = str(model.get("claimed_role") or "").strip()[:40]
    role = role if role and all(w in lowered for w in re.findall(r"[a-z]+", role.lower())) else None
    return {"start": start, "end": end, "team": team, "team_size": size, "role": role}
