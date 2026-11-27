"""Swappable rule-based natural-language and task-breakdown helpers."""

import re
from datetime import date, timedelta


_PREFIXES = re.compile(
    r"^(?:please\s+|remind me to\s+|remember to\s+|i need to\s+|don't forget to\s+)+",
    re.IGNORECASE,
)
_ISO_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_ORDINAL = re.compile(r"\b(?:on\s+)?(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", re.IGNORECASE)


def _next_month_day(today, day):
    year, month = today.year, today.month
    if day < 1 or day > 31:
        raise ValueError("day of month must be between 1 and 31")
    for _ in range(12):
        try:
            candidate = date(year, month, day)
        except ValueError:
            candidate = None
        if candidate is not None and candidate >= today:
            return candidate
        month += 1
        if month == 13:
            month, year = 1, year + 1
    raise ValueError("could not find a valid upcoming date")


def parse_task_text(text, today=None):
    """Parse a small, replaceable subset of reminder language into task input."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    source = " ".join(text.strip().split())
    if not source:
        return {"title": "", "description": "", "due_date": None, "recurrence": None}

    today = today or date.today()
    lowered = source.lower()
    recurrence = None
    recurrence_match = re.search(r"\bevery\s+(day|week|month|year)s?\b", lowered)
    if recurrence_match:
        recurrence = {
            "day": "daily",
            "week": "weekly",
            "month": "monthly",
            "year": "yearly",
        }[recurrence_match.group(1)]

    due_date = None
    if re.search(r"\btomorrow\b", lowered):
        due_date = today + timedelta(days=1)
    elif re.search(r"\btoday\b", lowered):
        due_date = today
    else:
        iso_match = _ISO_DATE.search(source)
        if iso_match:
            due_date = date.fromisoformat(iso_match.group(1))
        else:
            ordinal_match = _ORDINAL.search(source)
            if ordinal_match:
                due_date = _next_month_day(today, int(ordinal_match.group(1)))

    title = _PREFIXES.sub("", source)
    title = _ISO_DATE.sub("", title)
    title = re.sub(r"\b(?:today|tomorrow)\b", "", title, flags=re.IGNORECASE)
    title = _ORDINAL.sub("", title)
    title = re.sub(r"\bon\s+(?:the\s+)?", " ", title, flags=re.IGNORECASE)
    title = re.sub(r"\bevery\s+(?:day|week|month|year)s?\b", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\b(?:of|at|by|due)\b", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s+", " ", title).strip(" ,.-")
    if title:
        title = title[0].upper() + title[1:]

    return {
        "title": title[:255],
        "description": source,
        "due_date": due_date.isoformat() if due_date else None,
        "recurrence": recurrence,
    }


def break_down_task(task):
    """Return rule-based child task payloads; callers validate them before saving."""
    source = " ".join((task.description or task.title).strip().split())
    clauses = [
        part.strip(" .-\t")
        for part in re.split(r"\s*(?:,|;|\bthen\b|\band\b)\s*", source, flags=re.IGNORECASE)
    ]
    clauses = [clause for clause in clauses if clause]
    if len(clauses) <= 1:
        core = clauses[0] if clauses else task.title
        clauses = [f"Plan {core}", f"Complete {core}", f"Review {core}"]

    return [
        {
            "title": clause[:255],
            "description": clause,
            "completed": False,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "priority": task.priority,
            "recurrence": None,
        }
        for clause in clauses
    ]
