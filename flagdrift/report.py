"""Markdown report, suitable for a pull-request comment. Pure Python, no dependencies."""
from __future__ import annotations

from typing import Sequence

from .diff import Drift, FlagValue


def _cell(value: FlagValue | None) -> str:
    if value is None:
        return "_missing_"
    text = value.label().replace("|", "\\|").replace("\n", " ")
    return ("🟢 " if value.enabled else "🔴 ") + text


def to_markdown(envs: Sequence[str], drifts: Sequence[Drift]) -> str:
    header = "### Flagsmith drift report"
    if not drifts:
        return f"{header}\n\n✅ No drift across {', '.join(envs)}.\n"

    lines = [
        header,
        "",
        f"⚠️ **{len(drifts)} flag(s) differ** across {', '.join(envs)}.",
        "",
        "| Feature | " + " | ".join(envs) + " | Why |",
        "| --- |" + " --- |" * (len(envs) + 1),
    ]
    for d in drifts:
        cells = " | ".join(_cell(d.values[e]) for e in envs)
        lines.append(f"| `{d.feature}` | {cells} | {', '.join(d.reasons)} |")
    return "\n".join(lines) + "\n"
