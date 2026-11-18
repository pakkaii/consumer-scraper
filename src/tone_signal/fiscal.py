"""Turns a calendar date into the company's fiscal quarter, using the dates in config.toml."""

from __future__ import annotations

from bisect import bisect_left
from datetime import date, timedelta


class FiscalCalendar:
    """Looks up fiscal quarters from the [fiscal_calendar.quarter_ends] table.

    A quarter runs from the day after the previous quarter's end up to and
    including its own end date. Labels look like "FY2015Q1".
    """

    def __init__(self, quarter_ends: dict[str, list[str]]):
        entries: list[tuple[date, str]] = []
        for fiscal_year in sorted(quarter_ends):
            for number, day in enumerate(quarter_ends[fiscal_year], start=1):
                entries.append((date.fromisoformat(day), f"{fiscal_year}Q{number}"))
        entries.sort()
        self.ends = [end for end, _ in entries]
        self.labels = [label for _, label in entries]
        first_year = int(self.labels[0][2:6])
        # The first fiscal year in the table starts on 1 April of the year before.
        self.first_day = date(first_year - 1, 4, 1)

    def quarter_of(self, day: date) -> str | None:
        """The fiscal quarter containing day, or None when it is outside the table."""
        if day < self.first_day:
            return None
        index = bisect_left(self.ends, day)
        return self.labels[index] if index < len(self.ends) else None

    def span(self, label: str) -> tuple[date, date]:
        """First and last day of a quarter."""
        index = self.labels.index(label)
        start = self.first_day if index == 0 else self.ends[index - 1] + timedelta(days=1)
        return start, self.ends[index]
