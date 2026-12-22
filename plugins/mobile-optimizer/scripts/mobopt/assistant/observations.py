"""Render storage observations from allowlisted local measurements only."""

import json
import re

from mobopt.assistant import candidates, clarifications
from mobopt.render import human_size

CATEGORIES = {
    "Images": "Immagini",
    "Videos": "Video",
    "Audio": "Audio",
    "Documents": "Documenti",
    "Archives": "Archivi",
    "App installers": "Pacchetti di installazione",
    "Other": "Altro",
}

INSTRUCTION = (
    "Choose what to highlight in the measured Android storage report. "
    'Return only {"focus":"capacity"} for free or used space, '
    '{"focus":"largest"} to compare categories by size, or '
    '{"focus":"Videos"} with one of the supplied category names. '
    "Return {} if unclear. No figures, explanations, tools or commands.\n"
)


def for_provider(local):
    """Keep local category evidence private unless needed for the question."""
    text = local["question"].casefold()
    shared = {
        key: value
        for key, value in local.items()
        if key not in {"coverage", "categories"}
    }
    if "categories" not in local:
        return shared
    names = {
        "Images": r"photos?|images?|foto|immagin[ei]",
        "Videos": r"videos?|filmati",
        "Audio": r"audio|musica|music",
        "Documents": r"documents?|document[io]",
        "Archives": r"archives?|archivi[o]?",
        "App installers": r"apk|installers?|pacchetti",
        "Other": r"other|altro",
    }
    requested = {
        name for name, pattern in names.items() if re.search(rf"\b({pattern})\b", text)
    }
    if requested:
        shared["coverage"] = local["coverage"]
        shared["categories"] = [
            row for row in local["categories"] if row["name"] in requested
        ]
    elif re.search(
        r"\b(categories|category|breakdown|largest|most|categorie|categoria|ripartizione|più spazio)\b",
        text,
    ):
        return local
    return shared


def focus(reply):
    try:
        data = json.loads(reply, object_pairs_hook=candidates.unique_keys)
        if isinstance(data, dict) and set(data) == {"focus"}:
            return data["focus"]
    except (ValueError, RecursionError):
        pass
    return None


def render(question, shared, reply):
    """The provider can change emphasis, never the figures, labels or coverage."""
    it = clarifications.italian(question)
    free, total = shared["free_bytes"], shared["total_bytes"]
    free_label, used_label, total_label = (
        ("Liberi", "Usati", "Totale") if it else ("Free", "Used", "Total")
    )

    def amount(value, *, percentage=False):
        size = human_size(value)
        if percentage and total:
            size += f" ({value / total:.1%})"
        return size.replace(".", ",") if it else size

    summary = (
        f"{free_label} {amount(free, percentage=True)} · "
        f"{used_label} {amount(total - free, percentage=True)} · "
        f"{total_label} {amount(total)}."
    )
    lines = [summary]
    if stamp := shared.get("measured_at"):
        lines.append(("Misura del " if it else "Measured at ") + stamp + ".")
    coverage = shared.get("coverage")
    if coverage in {"complete", "partial"}:
        if coverage == "partial":
            lines.append("Scansione parziale." if it else "Partial scan.")
        else:
            lines.append("Scansione completa." if it else "Complete scan.")
        rows = shared["categories"]
        choice = focus(reply)
        if choice == "largest":
            rows = sorted(rows, key=lambda row: row["bytes"], reverse=True)
        elif isinstance(choice, str) and choice in CATEGORIES:
            rows = sorted(rows, key=lambda row: row["name"] != choice)
        if rows:
            lines.append("Solo file elencati." if it else "Listed files only.")
            lines.append(
                " | ".join(
                    f"{CATEGORIES[row['name']] if it else row['name']} · {row['count']} · {amount(row['bytes'])}"
                    for row in rows
                )
                + "."
            )
    else:
        lines.append(
            "Dati sui file non disponibili." if it else "File totals unavailable."
        )
    if shared.get("historical"):
        lines.append(
            "Ricollega il telefono per una misura aggiornata."
            if it
            else "Reconnect this phone for a current measurement."
        )
    return " ".join(lines)
