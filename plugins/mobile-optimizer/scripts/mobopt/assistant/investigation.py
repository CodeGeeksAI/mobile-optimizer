"""Bounded read-only phone checks. Only measured values reach these answers."""

from datetime import datetime, timezone

from mobopt.android import adb, disk, health, performance, system
from mobopt.assistant import capabilities, space_goal
from mobopt.assistant.budget import Budget, BudgetLimit
from mobopt.errors import OptimizerError
from mobopt.render import human_size

LABELS = {
    "storage": ("Storage", "Spazio"),
    "memory": ("RAM", "RAM"),
    "temperature": ("Battery temperature", "Temperatura batteria"),
    "cpu": ("CPU", "CPU"),
    "files": ("Shared files", "File condivisi"),
}


def storage(device):
    total, free = disk.data_partition(device)
    if not 0 < total < 2**53 or not 0 <= free <= total:
        raise ValueError
    return dict(total_bytes=total, free_bytes=free, method="df -k /data")


def memory(device):
    info = performance.read_memory(device)
    available, total = info["MemAvailable"], info["MemTotal"]
    if not 0 < total < 2**53 or not 0 <= available <= total:
        raise ValueError
    return dict(total_bytes=total, available_bytes=available, method="/proc/meminfo")


def temperature(device):
    celsius = system.battery_temperature(system.read_battery(device))
    if celsius is None:
        raise ValueError
    return dict(celsius=celsius, method="dumpsys battery")


def cpu(device):
    busy, capacity = performance.cpu_sample(device)
    if not 0 <= busy <= capacity or capacity <= 0:
        raise ValueError
    return dict(
        busy_percent=performance.busy_percent(busy, capacity), method="top · 2 s"
    )


def estimate_text(record, it):
    count, eligible = record["count"], record["eligible"]
    overlaps, images = record["overlaps"], record["excluded_images"]
    estimate = human_size(record["estimated_bytes"])
    shortfall = record["shortfall_bytes"]
    gap = human_size(shortfall)
    if shortfall >= 1024:
        gap += f" ({shortfall} B)"
    if record["coverage"] == "partial":
        coverage = "Scansione parziale" if it else "Partial scan"
        coverage += f" · {'Omissioni' if it else 'Gaps'} {record['gap_count']}"
        if record["permission_denied"]:
            coverage += " · accesso negato" if it else " · permission denied"
    else:
        coverage = "Scansione completa" if it else "Complete scan"
    if shortfall and count < eligible:
        remaining = record["remaining_after_all_bytes"]
        coverage += (
            f" · Limite di {count} file per elenco. Considerando tutti i file idonei, mancherebbero {remaining} B"
            if it
            else f" · Review limited to {count} files. Shortfall across all eligible files · {remaining} B"
        )
    if it:
        difference = (
            f"Con questi file mancano {gap}."
            if shortfall
            else "La stima copre l’obiettivo."
        )
        action = (
            "Rivedi e modifica l’elenco prima di preparare uno spostamento."
            if count
            else "Nessun file idoneo trovato."
        )
        return (
            f"Stima · {estimate} se sposti i file dopo aver verificato la copia. "
            f"{difference} La sola copia libera 0 B.\n"
            f"{coverage} · Memoria interna condivisa. Solo video, audio e pacchetti di installazione "
            f"riconosciuti dall’estensione. Immagini escluse · {images}. "
            f"File in più gruppi contati una volta · {overlaps}.\n"
            f"Ho sommato le dimensioni di {count} file su {eligible}, partendo dai più grandi. {action}"
        )
    difference = (
        f"Shortfall for these files · {gap}."
        if shortfall
        else "This estimate covers the target."
    )
    action = (
        "Review and adjust the list before preparing a move."
        if count
        else "No eligible files found."
    )
    return (
        f"Estimate · {estimate} if you move the files after verifying the copy. "
        f"{difference} A copy alone frees 0 B.\n"
        f"{coverage} · Internal shared storage. Only videos, audio and installers by extension. "
        f"Excluded images · {images}. Overlapping files counted once · {overlaps}.\n"
        f"I added the sizes of {count} of {eligible} eligible files, largest first. {action}"
    )


def render(checks, target, it):
    lines = []
    if target:
        lines.append(("Obiettivo · " if it else "Target · ") + human_size(target))
    for name, row in checks.items():
        label = LABELS[name][it]
        if row["status"] == "pending":
            lines.append(label + (" · Da verificare" if it else " · Pending"))
            continue
        if row["status"] == "unavailable":
            lines.append(label + (" · Non disponibile" if it else " · Unavailable"))
            continue
        if name == "files":
            value = estimate_text(row, it)
        elif name == "cpu":
            value = f"{row['busy_percent']}%" + (" in uso" if it else " busy")
        elif name == "temperature":
            value = f"{row['celsius']} °C"
        else:
            amount = row["free_bytes"] if name == "storage" else row["available_bytes"]
            total = human_size(row["total_bytes"])
            value = (
                human_size(amount)
                + (" disponibili su " if it else " available of ")
                + total
            )
        lines.append(f"{label} · {row['method']} · {row['measured_at']}\n{value}")

    if not target:
        hints = []
        disk_row, battery = checks["storage"], checks["temperature"]
        if disk_row["status"] == "measured" and (
            disk_row["free_bytes"] * 100
            < disk_row["total_bytes"] * health.LOW_STORAGE_PERCENT
        ):
            hints.append(
                "Lo spazio ridotto potrebbe incidere. Rivedi i file più grandi."
                if it
                else "Low storage could contribute. Review the largest files."
            )
        if battery.get("celsius", 0) > health.HOT_BATTERY_CELSIUS:
            hints.append(
                "Il calore potrebbe incidere. Confronta i valori a telefono freddo."
                if it
                else "Heat could contribute. Compare readings when the phone is cool."
            )
        lines.extend(hints)
        lines.append(
            "Questi controlli puntuali non misurano i tempi di risposta delle app né provano la causa. "
            "Ripetili durante il rallentamento e a riposo per confrontare i valori."
            if it
            else "These spot checks cannot measure app response times or establish a cause. "
            "Repeat during the slowdown and at idle to compare readings."
        )
    if any(row["status"] == "unavailable" for row in checks.values()):
        lines.append(
            "Verifica la connessione e i permessi e riprova."
            if it
            else "Check the connection and permissions and try again."
        )
    return "\n".join(lines)


def request(question):
    text = " ".join(question.casefold().split()).strip(" ?!.")
    if capabilities.SLOW_PHONE.fullmatch(text):
        return "slowness", None
    match = space_goal.GOAL.fullmatch(text) or space_goal.NEED.fullmatch(text)
    if match and (
        space_goal.EXCLUDE_PHOTOS.fullmatch(match[2] or "")
        or space_goal.FILES_ONLY.fullmatch(match[2] or "")
    ):
        return "reclaim", space_goal.target_bytes(match)


def investigate(question, serial, connected, payload):
    goal = request(question)
    if not goal:
        return None
    return run(goal, question, serial, connected, payload)


def run(goal, question, serial, connected, payload):
    kind, target = goal
    if kind == "slowness":
        tools = dict(storage=storage, memory=memory, temperature=temperature, cpu=cpu)
    else:
        if not 0 < target < 2**53:
            return {"status": "clarify"}
        tools = dict(
            storage=storage, files=lambda device: space_goal.candidates(device, target)
        )

    catalog = capabilities.catalog(connected=connected, profile=bool(serial))
    if not serial or not catalog.get(kind, {}).get("available"):
        return capabilities.unavailable(question)
    budget = Budget.load(payload)
    checks = {name: {"status": "pending"} for name in tools}
    try:
        budget.consult()
        device = adb.select_device(serial)
        for name, read in tools.items():
            if (
                kind == "slowness" and name not in catalog[kind].get("outputs", [])
            ) or (
                name in {"files", "storage"}
                and not catalog.get(name, {}).get("available")
            ):
                checks[name] = {"status": "unavailable"}
                continue
            budget.consult()
            try:
                record = read(device)
                checks[name] = dict(
                    status="measured",
                    measured_at=datetime.now(timezone.utc).isoformat(
                        timespec="seconds"
                    ),
                    **record,
                )
            except (OptimizerError, OSError, ValueError, KeyError, OverflowError):
                checks[name] = {"status": "unavailable"}
    except adb.AdbError:
        checks = {name: {"status": "unavailable"} for name in tools}
    except BudgetLimit:
        pass  # Keep the prior measurements and name the pending checks.

    summary = render(
        checks, target, bool(capabilities.ITALIAN.search(question.casefold()))
    )
    result = {
        "budget": budget.state(),
        "investigation": dict(kind=kind, checks=checks, target_bytes=target),
    }
    if any(row["status"] == "pending" for row in checks.values()):
        return dict(
            status="limit", partial=summary, limit_reason="consultations", **result
        )
    return dict(status="investigated", answer=summary, **result)
