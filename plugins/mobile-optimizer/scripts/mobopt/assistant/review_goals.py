"""Whole requests for editable maintenance plans. No approval or review token inputs."""

import re

from mobopt import runlog, sessions
from mobopt.android import adb, animations, app_change, app_restore, apps
from mobopt.assistant import space_goal
from mobopt.assistant.budget import Budget, BudgetLimit
from mobopt.errors import OptimizerError

INPUTS = {
    "analysis": [],
    "priorities": [],
    "space": ["target_bytes", "exclude_photos"],
    "uninstall": ["target"],
    "clear-data": ["target"],
    "restore-access": ["target"],
    "trim-caches": [],
    "kill-background": [],
    "compile": [],
    "animations": ["scale"],
    "restore-animations": [],
}

ACTIONS = {
    "analysis": r"analy[sz]e (?:my |the )?phone|(?:run |start )?(?:full )?phone analysis|analizza (?:il )?(?:mio )?telefono|(?:avvia )?analisi (?:completa )?del telefono",
    "priorities": r"what should i do first|(?:show (?:me )?)?(?:top )?(?:priorities|recommendations)|cosa (?:mi consigli di )?fare (?:prima|per prima cosa)|(?:quali sono |mostrami )?(?:le )?priorità|cosa mi consigli",
    "trim-caches": r"(?:clear|trim) (?:all )?app caches?|clear caches across all apps|(?:svuota|pulisci) (?:la )?cache (?:di tutte le|delle) app",
    "kill-background": r"close (?:cached )?background apps|chiudi (?:le )?app (?:in cache )?in background",
    "compile": r"recompile (?:all )?apps(?: using usage profiles)?|ricompila (?:le )?app",
    "restore-animations": r"restore (?:the )?(?:previous )?animation(?:s| settings| scales)|ripristina (?:le )?animazioni(?: precedenti)?",
}
APP_ACTIONS = {
    "uninstall": r"uninstall|disinstalla",
    "clear-data": r"clear (?:all )?(?:app )?data (?:for|of)|(?:azzera|cancella) (?:tutti )?i dati (?:di|dell'app)",
    "restore-access": r"restore access to|ripristina (?:l')?accesso a",
}
APP_TOPIC = re.compile(
    r"\b(?:uninstall|disinstalla|reset|resetta|azzera|clear (?:all )?(?:app )?data|"
    r"cancella i dati|restore access|ripristina l'accesso)\b"
)
OTHER_TOPIC = re.compile(
    r"\b(?:animations?|animazioni|recompile|ricompila|analy[sz]e|analizza|priorities|priorità|"
    r"background apps|app in background|adb shell|--confirm)\b"
)
SPACE_TOPIC = re.compile(
    r"^(?:.*?\b)?(?:libera(?:mi|re)?|free(?: up)?|reclaim|recupera(?:re)?) (?:at least |almeno )?\d"
)


def request(question, text, *, workspace):
    text = re.sub(r"^(?:please |per favore )", "", text)
    goal = space_goal.GOAL.fullmatch(text) or space_goal.NEED.fullmatch(text)
    if goal:
        # Keep the CLI's earlier file-only estimate and selection flows. The
        # workspace uses the same editable combined plan as the Overview button.
        if not workspace:
            return None
        qualifier = goal[2]
        target = space_goal.target_bytes(goal)
        if 0 < target < 2**53 and (
            not qualifier or space_goal.EXCLUDE_PHOTOS.fullmatch(qualifier)
        ):
            return dict(
                action="space", target_bytes=target, exclude_photos=bool(qualifier)
            )
        return None
    for action, pattern in ACTIONS.items():
        if re.fullmatch(pattern, text):
            return dict(action=action)
    if scale := re.fullmatch(
        r"(?:set (?:animation duration|animations) to|imposta (?:le )?animazioni a) (0|0[.,]5|1[.,]0)[x×]?",
        text,
    ):
        return dict(action="animations", scale=scale[1].replace(",", "."))
    if text in ("disable animations", "disattiva le animazioni"):
        return dict(action="animations", scale="0")
    # Keep case in Android package identifiers. Never use a partial name.
    original = " ".join(question.replace("’", "'").split()).rstrip(" ?!.")
    for action, pattern in APP_ACTIONS.items():
        if match := re.fullmatch(
            rf"(?:please |per favore )?(?:{pattern}) ([\w.]+(?: [\w.]+){{0,5}})",
            original,
            re.IGNORECASE,
        ):
            target = match[1]
            if re.search(
                r"\b(?:and|or|except|without|only|yes|confirm|e|o|tranne|senza|solo|sì|conferma)\b",
                target.casefold(),
            ):
                return None
            return dict(action=action, target=target)


def clarification(text, it):
    if APP_TOPIC.search(text):
        return (
            "Specifica una sola app con il nome esatto o il pacchetto e scegli fra disinstallazione, cancellazione dei dati o ripristino dell’accesso."
            if it
            else "Give one exact app name or package and specify uninstall, clear data or restore access."
        )
    if SPACE_TOPIC.search(text):
        goal = space_goal.GOAL.fullmatch(text)
        if (
            goal
            and 0 < space_goal.target_bytes(goal) < 2**53
            and (
                not goal[2]
                or space_goal.FILES_ONLY.fullmatch(goal[2])
                or space_goal.PROTECTION.fullmatch(goal[2])
                or space_goal.EXCLUDE_PHOTOS.fullmatch(goal[2])
            )
        ):
            return None  # The existing year-bounded file selection.
        return (
            "Importo o condizioni non supportati. Indica un obiettivo in GB e se vuoi escludere le foto. Nessuna condizione è stata applicata."
            if it
            else "Unsupported amount or conditions. Specify a target in GB and whether to exclude photos. No conditions were applied."
        )
    if OTHER_TOPIC.search(text) or text in ("yes", "confirm", "sì", "si", "conferma"):
        return (
            "La richiesta completa non è supportata. Indica una sola operazione e confermala nella sua anteprima."
            if it
            else "The full request is unsupported. Specify one action and confirm it in its review."
        )


def resolve_target(proposal, serial, it, payload):
    """Derive identifiers locally. The actual review rechecks the live target."""
    action = proposal["action"]
    budget = Budget.load(payload)
    sessions.bind_phone(serial)
    try:
        budget.consult()
        if action in ("restore-access", "restore-animations"):
            records = runlog.read_journal(serial)
            if action == "restore-access":
                entry = app_restore.candidates(records).get(proposal["target"])
            else:
                entry = animations.candidate(records)
            if not entry:
                return dict(
                    status="clarify",
                    reason="unverified_meaning",
                    answer=(
                        "Verifica in Attività i ripristini disponibili per questo telefono. Per un’app indica il pacchetto esatto."
                        if it
                        else "Check Activity for available restorations on this phone. For an app, give the exact package."
                    ),
                )
            target = dict(record=entry["record"])
        else:
            device = adb.select_device(serial)
            budget.consult()
            name = proposal["target"]
            if apps.PACKAGE_NAME.fullmatch(name):
                package = name
            else:
                matches = [
                    package
                    for package, label in apps.package_labels(device).items()
                    if label.casefold() == name.casefold()
                ]
                if len(matches) != 1:
                    raise OptimizerError("choose one installed app")
                package = matches[0]
            apps.require_installed(device, package, primary=True)
            app_change.check_protection(device, package)
            target = dict(package=package)
    except BudgetLimit:
        return dict(status="limit", limit_reason="consultations", budget=budget.state())
    except (OptimizerError, OSError):
        return dict(
            status="clarify",
            reason="unverified_meaning",
            budget=budget.state(),
            answer=(
                "Non riesco a verificare una sola app modificabile. Controlla Applicazioni e indica il pacchetto esatto."
                if it
                else "I could not verify one eligible app. Check Apps and specify the exact package."
            ),
        )
    return dict(
        status="proposed", proposal=dict(action=action, **target), budget=budget.state()
    )
