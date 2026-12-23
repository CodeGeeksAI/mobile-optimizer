"""Ordered, aggregate-only findings from one read-only analysis."""

from mobopt.android import apps, health
from mobopt.render import Column, Table, human_size

LARGE_BYTES = 512 * 1024**2
IDLE_DAYS = 60
LOW_RAM_PERCENT = 10

PRIORITIES = {
    "attention": "Needs attention",
    "recommended": "Recommended",
    "review": "Worth reviewing",
    "optional": "Optional",
}


def rank(reports: dict) -> list[dict]:
    """Lead with direct warnings, then measured checks, estimates and tidying."""
    result = []

    def add(kind, priority, check, value):
        reason, step = explain(kind, value)
        result.append(
            dict(
                kind=kind,
                priority=priority,
                check=check,
                value=value,
                reason=reason,
                next_step=step,
            )
        )

    summary = reports.get("health", {})
    performance = reports.get("performance", {})
    storage = reports.get("storage", {})
    # Health and Performance can capture the same warning. Keep one link to
    # a report with the actual reading, including when a check was denied.
    temperature = summary.get("temperature_c", {})
    if (
        temperature.get("status") == health.WARNING
        and temperature.get("value") is not None
    ):
        add("heat", "attention", "health", temperature["value"])
    elif performance.get("hot") and performance.get("temperature_c") is not None:
        add("heat", "attention", "performance", performance["temperature_c"])

    total, free = storage.get("total_bytes"), storage.get("free_bytes")
    fallback = summary.get("free_bytes", {})
    if total and free is not None:
        if health.storage_check(total, free).status == health.WARNING:
            add("low_space", "attention", "storage", free)
    elif fallback.get("status") == health.WARNING and fallback.get("value") is not None:
        add("low_space", "attention", "health", fallback["value"])
    elif performance.get("low_storage") and performance.get("free_bytes") is not None:
        add("low_space", "attention", "performance", performance["free_bytes"])

    # Two low readings warrant another check. A CPU sample alone says little.
    ram = performance.get("total_ram_bytes")
    first = summary.get("available_ram_bytes", {}).get("value")
    second = performance.get("available_ram_bytes")
    if ram and first is not None and second is not None:
        if max(first, second) * 100 < LOW_RAM_PERCENT * ram:
            add("low_memory", "recommended", "performance", second)

    groups = {g["id"]: g for g in reports.get("cleanup", {}).get("groups", [])}
    # Android supplies no refresh time. Never sum this estimate with per-app
    # cache sizes or treat the measurement timestamp as cache freshness.
    cache = groups.get("app-caches", {})
    estimate = apps.estimate(cache.get("bytes"))
    if cache.get("coverage") == "estimated" and estimate and estimate >= LARGE_BYTES:
        add("cache", "recommended", "cleanup", estimate)

    idle = sum(
        1
        for app in reports.get("apps", {}).get("apps", [])
        if app["status"] == "installed"
        and app["idle_days"] is not None
        and app["idle_days"] >= IDLE_DAYS
        and app["app_bytes"] is not None
        and app["data_bytes"] is not None
        and app["app_bytes"] + app["data_bytes"] >= LARGE_BYTES
    )
    if idle:
        add("idle_apps", "review", "apps", idle)

    folders = groups.get("empty-folders", {})
    if folders.get("coverage") == "complete" and folders.get("count"):
        add("empty_folders", "optional", "cleanup", folders["count"])
    return result


def explain(kind, value):
    if kind == "heat":
        return (
            f"High battery temperature ({value} °C)",
            "Pause heavy tasks and let the phone cool.",
        )
    if kind == "low_space":
        return (
            f"Only {human_size(value)} free for updates",
            "Check space use before downloading.",
        )
    if kind == "low_memory":
        return (
            f"Low available RAM twice, latest {human_size(value)}",
            "Check memory use again under normal load.",
        )
    if kind == "cache":
        return (
            f"App caches estimated at {human_size(value)}, possibly stale",
            "Check the estimate. Apps may open more slowly while rebuilding caches.",
        )
    if kind == "idle_apps":
        return (
            f"Large apps by estimated size with no recorded use for {IDLE_DAYS}+ days: {value}",
            "Review usage and personal data.",
        )
    return (
        f"Empty folders: {value}",
        "Review for tidiness only. Removal frees no file space.",
    )


def leading(findings: list[dict]) -> Table:
    return Table(
        "Priorities",
        [Column(label) for label in ("Priority", "Reason", "Next step", "Report")],
        [
            [
                PRIORITIES[item["priority"]],
                item["reason"],
                item["next_step"],
                item["check"].capitalize(),
            ]
            for item in findings[:3]
        ],
    )
