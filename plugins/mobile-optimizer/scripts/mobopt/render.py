"""Report structure shared by every command, printed as Markdown or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

TEXT = "text"
NUMBER = "number"
BYTES = "bytes"
SIZE_UNITS = ("B", "KB", "MB", "GB", "TB")
SIZE_STEP = 1024
RIGHT_ALIGNED = {NUMBER, BYTES}


@dataclass
class Column:
    header: str
    kind: str = TEXT


@dataclass
class Table:
    title: str
    columns: list[Column]
    rows: list[list]


@dataclass
class Report:
    title: str
    tables: list[Table] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    data: dict | None = None


def human_size(size: int) -> str:
    value = float(size)
    for unit in SIZE_UNITS[:-1]:
        if abs(value) < SIZE_STEP:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= SIZE_STEP
    return f"{value:.1f} {SIZE_UNITS[-1]}"


def format_cell(value, kind: str) -> str:
    if value is None:
        return "-"
    if kind == BYTES:
        return human_size(value)
    return str(value).replace("|", "\\|").replace("\n", " ")


def table_to_markdown(table: Table) -> str:
    lines = [f"## {table.title}", ""]
    if not table.rows:
        return "\n".join([*lines, "Nothing found."])
    kinds = [column.kind for column in table.columns]
    lines.append("| " + " | ".join(column.header for column in table.columns) + " |")
    lines.append(
        "| "
        + " | ".join("---:" if kind in RIGHT_ALIGNED else "---" for kind in kinds)
        + " |"
    )
    for row in table.rows:
        cells = (format_cell(value, kind) for value, kind in zip(row, kinds))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def to_markdown(report: Report) -> str:
    blocks = [f"# {report.title}"]
    blocks.extend(table_to_markdown(table) for table in report.tables)
    if report.notes:
        blocks.append("\n".join(f"- {note}" for note in report.notes))
    return "\n\n".join(blocks)


def to_json(report: Report) -> str:
    payload = asdict(report)
    if report.data is None:
        del payload["data"]
    return json.dumps(payload, ensure_ascii=False, indent=2)
