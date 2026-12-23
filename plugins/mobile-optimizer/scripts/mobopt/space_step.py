"""One approval and one durable checkpoint at a time for a measured space goal."""

from __future__ import annotations

import json
import secrets
from types import SimpleNamespace

from mobopt import deletion, transfer, transfer_job, transfer_plan, transfer_timings
from mobopt.android import app_change, cleanup, files, optimization
from mobopt.errors import OptimizerError
from mobopt.render import Report
from mobopt.selection import require, valid_id

REVIEW = "review the next step again on the original phone"
TRANSFERS = ("copy", "move")
ORDER = (*TRANSFERS, "trash", "trim-caches", "thumbnail-cache", "uninstall")


def read(catalog):
    path = catalog.with_suffix(".steps")
    try:
        if not path.exists():
            return dict(outcomes=[], transfers=[])
        state = json.loads(path.read_bytes())
        require(
            isinstance(state, dict)
            and isinstance(state.get("outcomes"), list)
            and isinstance(state.get("transfers"), list),
            REVIEW,
        )
        return state
    except (OSError, ValueError) as exc:
        raise OptimizerError(REVIEW) from exc


def invalidate(catalog):
    """An edit invalidates an outstanding token even if later undone."""
    try:
        with transfer_job.file_lock(catalog):
            progress = read(catalog)
            if progress.pop("review", None):
                transfer_plan.write_json(catalog.with_suffix(".steps"), progress)
    except OSError as exc:
        raise OptimizerError(REVIEW) from exc


def summary(progress, target, included):
    before, after = progress.get("before"), progress.get("after")
    change = after - before if before is not None and after is not None else None
    pending = progress.get("pending")
    action = (
        pending["action"]
        if pending
        else next((a for a in ORDER if any(i["action"] == a for i in included)), None)
    )
    blocked = progress.get("blocked") or (
        pending
        and pending["ids"] != [r["id"] for r in included if r["action"] == action]
    )
    return dict(
        outcomes=progress["outcomes"],
        next_action=None if blocked else action,
        transfer_blocked=bool(blocked),
        resuming=bool(pending),
        phone_free_before=before,
        phone_free_after=after,
        measured_change_bytes=change,
        observed_gap_bytes=max(0, target - change) if change is not None else None,
    )


def transfer_run(device, reference, action, resume, confirm):
    args = SimpleNamespace(
        step="resume" if resume else "run",
        serial=device.serial,
        mode=action,
        plan=reference,
        confirm=confirm,
        json=True,
    )
    return transfer.report(args, device=device)


def preview(device, plan, rows, folder, pending):
    action = plan["next_action"]
    if pending:
        require(not folder, REVIEW)
        return transfer_run(device, pending["plan"], action, True, False)
    if action in (*TRANSFERS, "trash"):
        selection = dict(
            serial=device.serial,
            files=[r["file"] for r in rows],
            manual=[r["id"] for r in rows],
            excluded=plan["excluded"],
            scope=None,
        )
        if action == "trash":
            job = deletion.preview(device, selection, folder)
            return deletion.result(job, "preview", job["items"], deletion.space(job))
        # Ask the transfer engine to halt on the first failure and require
        # exact identities again before starting this sequence.
        selection["sequence"] = transfer_plan.fingerprint(selection)
        job = transfer.preview(device, selection, action, folder)
        free, capacity = transfer.plan_space(job)
        return transfer.result(job, "preview", job["items"], free, capacity=capacity)
    require(not folder, REVIEW)
    if action == "trim-caches":
        return optimization.trim_caches(device)
    if action == "thumbnail-cache":
        return cleanup.technical(device, plan["cleanup_id"], action)
    report = app_change.uninstall(device, rows[0]["package"], False, None)
    require(not report.data["preinstalled"], REVIEW)
    return report


def apply(device, plan, rows, reference, resume, allow_media):
    action = plan["next_action"]
    if action in TRANSFERS:
        return transfer_run(device, reference, action, resume, True)
    if action == "trash":
        args = SimpleNamespace(
            step="run",
            serial=device.serial,
            plan=reference,
            permanent=False,
            allow_media=allow_media,
            confirm=True,
        )
        return deletion.report(args, device=device)
    if action == "trim-caches":
        return optimization.trim_caches(device, True, reference)
    if action == "thumbnail-cache":
        return cleanup.technical(device, plan["cleanup_id"], action, True, reference)
    return app_change.uninstall(device, rows[0]["package"], True, reference)


def outcomes(rows, result):
    items = {item["id"]: item for item in result.get("items", [])}
    for row in rows:
        key, action = row["id"], row["action"]
        item = items.get(key, {})
        status = result.get("outcome", result.get("status", "uncertain"))
        if item:
            status = item["outcome"]
        yield dict(
            id=key,
            action=action,
            status=status,
            target=row.get("package") or row.get("file", {}).get("path"),
            removal=item.get("removal"),
            remaining=result.get("remaining"),
            uncertain=result.get("uncertain"),
        )


def run(device, args, request):
    from mobopt import space_plan

    require(args.serial == device.serial, REVIEW)
    catalog = space_plan.catalog_path(device.serial, request.get("plan_id"))
    try:
        with transfer_job.file_lock(catalog):
            plan = space_plan.edit(device.serial, request)
            progress = read(catalog)
            path = catalog.with_suffix(".steps")
            with transfer_timings.measure(args.confirm):
                return advance(device, args, plan, progress, path, request)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        raise OptimizerError(REVIEW) from exc


def advance(device, args, plan, progress, path, request):
    from mobopt import space_plan

    action = plan["next_action"]
    require(action in ORDER, "choose another available action before reviewing")
    rows = [r for r in plan["selected"] if r["action"] == action]
    if action == "uninstall":
        rows = rows[:1]
    pending = progress.get("pending")
    if pending:
        # Never resume into a different selection or against a newly excluded file.
        require(pending["ids"] == [r["id"] for r in rows], REVIEW)
    require(rows, REVIEW)
    media = action in ("move", "trash") and any(
        files.category_of(row["file"]["path"]) in files.MEDIA_CATEGORIES | {files.OTHER}
        for row in rows
    )
    review = progress.pop("review", None)
    if review:
        # Even a failed prerequisite invalidates the previous approval.
        transfer_plan.write_json(path, progress)
    for previous in progress["transfers"]:
        deletion.require_transfer(dict(serial=device.serial, after_transfer=previous))
    scope = transfer_plan.fingerprint(plan)
    if not args.confirm:
        require(not args.review and not args.allow_media, REVIEW)
        report = preview(device, plan, rows, args.dest, pending)
        detail = report.data
        reference = detail.get("plan") or detail["review"]
        token = secrets.token_hex(32)
        ready = all(
            i["outcome"] in ("ready", "copied", "archived")
            for i in detail.get("items", [])
        )
        if action == "trash":
            ready = (
                ready
                and detail["free_bytes"] is not None
                and detail["free_bytes"] >= detail["bytes"]
            )
        if ready:
            progress["review"] = dict(token=token, scope=scope, reference=reference)
            transfer_plan.write_json(path, progress)
        report.data = dict(
            serial=device.serial,
            plan_id=plan["plan_id"],
            action=action,
            review=token,
            ready=ready,
            requires_media=media,
            detail=detail,
        )
        report.notes = [n for n in report.notes if "--confirm" not in n]
        if action == "thumbnail-cache":
            report.notes.append(
                "Permanent removal of generated thumbnails. No recovery copy."
            )
        report.notes.append(
            f"Review only this step. After approval, repeat space step with --review {token} --confirm"
            + (" --allow-media." if media else ".")
            if ready
            else "Skipped or changed targets. Edit and review again."
        )
        return report

    require(
        not args.dest
        and review
        and valid_id(args.review)
        and args.review == review["token"]
        and scope == review["scope"],
        REVIEW,
    )
    require(
        not media or args.allow_media,
        "review the exact files and authorize media with --allow-media",
    )
    reference = review["reference"]
    if "before" not in progress:
        progress["before"] = optimization.free_space(device)
    progress["after"] = None
    # Consume before invoking the engine. A process killed during a removal
    # cannot authorize a second attempt. Only native transfer jobs can resume.
    ids = {i["id"] for i in rows}
    previous = [r for r in progress["outcomes"] if r["id"] not in ids]
    progress["outcomes"] = previous + list(outcomes(rows, {}))
    if action in TRANSFERS:
        progress["pending"] = dict(
            action=action, ids=[r["id"] for r in rows], plan=reference
        )
    transfer_plan.write_json(path, progress)
    try:
        result = apply(
            device, plan, rows, reference, bool(pending), args.allow_media or not media
        ).data
    except OptimizerError:
        if action in TRANSFERS and not pending:
            job = transfer_plan.load(device.serial, action, reference)
            if not transfer_job.Job(job).state:
                # The volume or evidence failed before the job started.
                progress.pop("pending")
                progress["outcomes"] = previous
                transfer_plan.write_json(path, progress)
        raise
    if action in TRANSFERS and result["status"] != "paused":
        progress.pop("pending")
        if result["status"] == "complete":
            progress["transfers"].append(reference)
        else:
            progress["blocked"] = True
    progress["outcomes"] = previous + list(outcomes(rows, result))
    progress["after"] = optimization.free_space(device)
    transfer_plan.write_json(path, progress)
    data = space_plan.edit(device.serial, request)
    report = Report("Space goal progress", data=data)
    report.notes.extend(
        f"{row['target'] or row['action']} · {row['status']} · {row['removal'] or '-'}"
        for row in progress["outcomes"]
    )
    if progress.get("blocked"):
        report.notes.append(
            "Incomplete transfer. Further steps blocked. Check Activity and start a fresh plan."
        )
    gap = data["observed_gap_bytes"]
    report.notes.append(
        f"Observed gap: {gap} bytes."
        if gap is not None
        else "Observed gap unavailable."
    )
    return report
