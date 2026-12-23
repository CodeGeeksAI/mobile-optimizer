"""Propose filters, then compare the owner's actual selection with a space target."""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal
from heapq import heappush, heappushpop

from mobopt.android import browser
from mobopt.android.file_filters import Criteria
from mobopt.android.files import CATEGORY_EXTENSIONS, SHARED_STORAGE
from mobopt.assistant import views
from mobopt.assistant.network import Failure

GB = 1024**3
GOAL = re.compile(
    r"(?:(?:i want to|please|can you|(?:can you )?help me(?: to)?|how can i|"
    r"vorrei|voglio|puoi|aiutami a|puoi aiutarmi a|come posso) )?"
    r"(?:free(?: up)?|reclaim|recover|libera(?:mi|re)?|recupera(?:re)?) "
    r"(?:at least |almeno )?(\d{1,7}(?:[.,]\d{1,3})?)\s*gb"
    r"(?: of space| di spazio)?(?: (.+))?"
)
NEED = re.compile(
    r"(?:ho bisogno di|mi servono|i need) (?:at least |almeno )?"
    r"(\d{1,7}(?:[.,]\d{1,3})?)\s*gb(?: of space| di spazio)?(?: (.+))?"
)
EXCLUDE_PHOTOS = re.compile(
    r"(?:(?:without (?:losing|touching|moving|deleting)|excluding|except) "
    r"(?:(?:any|my|the) )?(?:photos|pictures|photographs)|"
    r"(?:senza (?:perdere|toccare|spostare|cancellare|eliminare)|escludendo|escluse) "
    r"(?:le (?:mie )?)?(?:foto|fotografie))"
)
FILES_ONLY = re.compile(r"(?:from files only|solo dai file) " + EXCLUDE_PHOTOS.pattern)
PROTECTION = re.compile(
    r"(?:(?:without (?:touching|moving)|excluding) (?:my )?photos (?:or|and) videos (?:from|since)"
    r"|senza (?:toccare|spostare) (?:le )?foto (?:o|e|né) (?:i )?video (?:dal|a partire dal)) "
    r"((?:19|20)\d\d)(?: onward[s]?| and later| or later| in poi)?"
)


def target_bytes(match):
    return round(Decimal(match[1].replace(",", ".")) * GB)


def propose(text, current, count):
    # A need for space by itself does not imply a request to move files.
    # The read-only estimate with explicit exclusions is resolved first.
    if NEED.fullmatch(text):
        return {"status": "clarify"}
    match = GOAL.fullmatch(text)
    if not match:
        return None
    target = target_bytes(match)
    if not 0 < target < 2**53:
        return {"status": "clarify"}
    proposal = {"action": "prepare", "operation": "move", "target_bytes": target}
    condition = match[2]
    # Do not silently drop extra requirements or replace existing restrictions.
    if condition:
        protected = PROTECTION.fullmatch(condition)
        if not protected:
            return {"status": "clarify"}
        ceiling = f"{int(protected[1]) - 1}-12-31"
        current = replace(current, date_to=min(current.date_to or ceiling, ceiling))
    if condition or not count:
        if current.category not in (None, "video"):
            return {"status": "clarify"}
        criteria = replace(
            current, category="video", min_bytes=max(current.min_bytes or 0, GB + 1)
        )
        proposal["criteria"] = criteria.report()
    return {"status": "proposed", "proposal": proposal}


def estimate(payload):
    target = payload["target_bytes"]
    selected = payload["selected_bytes"]
    mode = payload["operation"]
    if (
        type(target) is not int
        or not 0 < target < 2**53
        or type(selected) is not int
        or not 0 <= selected < 2**53
        or mode not in ("copy", "move")
    ):
        raise Failure("invalid")
    estimate = selected if mode == "move" else 0
    return {
        "status": "estimated",
        "target_bytes": target,
        "operation": mode,
        "estimated_bytes": estimate,
        "shortfall_bytes": max(0, target - estimate),
    }


def candidates(device, target):
    """Keep only inert references to the largest eligible internal files."""
    groups = ("Videos", "Audio", "App installers")
    extensions = sorted(set().union(*(CATEGORY_EXTENSIONS[k] for k in groups)))
    eligible = eligible_bytes = overlaps = images = 0
    ranked = []

    def collect(batch):
        nonlocal eligible, eligible_bytes, overlaps, images
        # The browser already deduplicates by phone and path across batches.
        # Each file has one primary type, even inside chat or Downloads.
        for item in batch["files"]:
            if not item["path"].startswith(SHARED_STORAGE):
                continue
            if item["category"] == "Images":
                images += 1
            if item["category"] not in groups or not item["size"]:
                continue
            eligible += 1
            eligible_bytes += item["size"]
            if {"download", "messaging-media", "screen-recording"}.intersection(
                item["categories"]
            ):
                overlaps += 1
            reference = (item["size"], item["id"], item["modified"])
            if len(ranked) < views.MAX_FILES:
                heappush(ranked, reference)
            else:
                heappushpop(ranked, reference)

    scan = browser.scan(device, emit=collect).data
    files = []
    total = 0
    for size, identity, modified in sorted(ranked, reverse=True):
        files.append(dict(id=identity, size=size, modified=modified))
        total += size
        if total >= target:
            break
    if eligible_bytes >= 2**53:
        raise ValueError("invalid file totals")
    calculation = estimate(
        {"operation": "move", "target_bytes": target, "selected_bytes": total}
    )
    return {
        "method": "files scan",
        "coverage": scan["status"],
        "gap_count": len(scan["gaps"]),
        "permission_denied": "permission" in scan["gap_reasons"].values(),
        "excluded_images": images,
        "overlaps": overlaps,
        "eligible": eligible,
        "eligible_bytes": eligible_bytes,
        "remaining_after_all_bytes": max(0, target - eligible_bytes),
        "count": len(files),
        "estimated_bytes": calculation["estimated_bytes"],
        "shortfall_bytes": calculation["shortfall_bytes"],
        "view": {"criteria": Criteria(extensions=extensions).report(), "files": files},
    }
