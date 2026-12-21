"""Explicit, exact phrases for independent file queries. Never retain a plan."""

from __future__ import annotations

import json
import re
import secrets

from mobopt import destinations, runlog, sessions, transfer_plan
from mobopt.android.file_filters import Criteria
from mobopt.android.files import CATEGORY_BY_EXTENSION
from mobopt.assistant import (
    capabilities,
    clarifications,
    disclosure,
    proposals,
    validation,
)
from mobopt.errors import OptimizerError
from mobopt.selection import require

INVALID = "review a unique, non-personal phrase and an independent file search"
ID = re.compile("[0-9a-f]{32}")
# Only these complete triggers may cross a customer boundary. In particular,
# never derive a shared key from a masked owner verb or a customer question.
PROFESSIONAL = (
    "heavy rotation",
    "quick check",
    "weekly roundup",
    "routine backup",
    "daily review",
    "pezzi grossi",
    "controllo rapido",
    "rassegna settimanale",
    "backup veloce",
    "revisione quotidiana",
)
ACTIONS = {"show", "select", "total", *proposals.OPERATIONS}
FIELDS = {
    "source",
    "category",
    "extensions",
    "min_bytes",
    "max_bytes",
    "largest",
    "latest",
    "date_from",
    "date_to",
    "date_basis",
    "exclude_month",
    "exclude_year",
}
# These neutral words can also form standalone nicknames. An unfamiliar
# verb instead needs a fully checkable object (e.g. “raduna i filmati”).
LABELS = frozenset(
    """
    heavy rotation big hitters reels picks usual routine weekly monthly quick
    cleanup check roundup digest backup archive space savers bulky highlights
    clips review giants favorites round daily
    pezzi grossi pesi massimi soliti giro rapido veloce controllo settimanale
    mensile quotidiano pulizia archivio rassegna preferiti ingombranti pesanti
    giganti raccolta promemoria revisione classifica
    """.split()
)


def registry(serial):
    require(isinstance(serial, str) and serial.strip(), INVALID)
    if sessions.current():
        return sessions.professional() / "phrases.json"
    return (
        runlog.home()
        / "phrases"
        / (transfer_plan.fingerprint({"phone": serial}) + ".json")
    )


def read(serial):
    try:
        entries = json.loads(
            registry(serial).read_bytes(), object_pairs_hook=validation.unique_keys
        )
    except FileNotFoundError:
        return {}
    require(
        isinstance(entries, dict) and all(ID.fullmatch(key) for key in entries), INVALID
    )
    return entries


def filters(text):
    # Reconstruct the same evidence used for provider proposals, including
    # ordering. Do not retain the question, returned clauses or supplied JSON.
    fields = validation.segment(text)
    if not fields and ", " in text:
        parts = re.split(r", (?!first |prim[ie] )", text)
        fields = validation.evidence(
            text,
            [
                part + ("," if i + 1 < len(parts) else "")
                for i, part in enumerate(parts)
            ],
        )
    return fields


def interpretation(serial, text):
    require(isinstance(text, str) and 0 < len(text) <= 320, INVALID)
    action, body = proposals.verb(proposals.sentence(text))
    body, target = proposals.transfer_target(action, body)
    require(action in ACTIONS and not validation.ONLY.search(body.casefold()), INVALID)
    fields = filters(proposals.search_scope(body).casefold())
    require(fields, INVALID)
    ref = None
    if target:
        ref = destinations.binding(serial, target["destination_alias"])["registration"]
    return dict(action=action, params=fields, destination=ref)


MASK = "…"
RESERVED = frozenset(
    """
    no not never non mai senza without except tranne evita avoid skip ignore
    exclude escludi togli ometti lascia keep older newer before after prima dopo
    these those selected visible visibili selezionati annulla undo confirm conferma
    admin password private manual named name nome delete move copy add elimina
    sposta copia aggiungi cancella and or ed oppure none nothing nessun nessuna
    """.split()
)


def match_key(serial, pattern):
    if sessions.current():
        require(pattern in PROFESSIONAL, INVALID)
        return transfer_plan.fingerprint({"professional": pattern})
    return transfer_plan.fingerprint({"phone": serial, "trigger": pattern})


def safe_pattern(serial, pattern, intent):
    if sessions.current():
        require(pattern in PROFESSIONAL and serial.casefold() not in pattern, INVALID)
        return pattern
    # The fingerprint permits an exact local match without recording a novel
    # verb that could itself contain a name. Recheck all remaining words.
    require(
        0 < len(pattern) <= 160 and pattern == clarifications.clean(pattern), INVALID
    )
    require(re.fullmatch(r"[a-z0-9àèéìòù, <>=≤≥'-]+", pattern), INVALID)
    require(
        not disclosure.BLOCKED.search(pattern) and serial.casefold() not in pattern,
        INVALID,
    )
    word, _, body = pattern.partition(" ")
    if word in LABELS:
        return pattern
    if proposals.verb(pattern)[1] != pattern or filters(pattern):
        require(interpretation(serial, pattern) == intent, INVALID)
        return pattern
    require(re.fullmatch("[a-zàèéìòù]{3,24}", word) and body, INVALID)
    require(
        word not in RESERVED | disclosure.ROUTINE and not proposals.RANK.search(word),
        INVALID,
    )
    return MASK + " " + body


def check_pattern(serial, pattern, intent):
    if pattern.startswith(MASK + " "):
        body = pattern[2:]
        require(re.fullmatch(r"[a-z0-9àèéìòù, <>=≤≥'-]+", body), INVALID)
        if body.endswith((" in archivio", " to archive")):
            require(intent["action"] in {"move", "copy"}, INVALID)
            body = body.rsplit(" ", 2)[0]
        body, target = proposals.transfer_target(intent["action"], body)
        if target:
            ref = destinations.binding(serial, target["destination_alias"])[
                "registration"
            ]
            require(ref == intent["destination"], INVALID)
    else:
        require(safe_pattern(serial, pattern, intent) == pattern, INVALID)
        words = pattern.split()
        if words[0] not in LABELS:
            return
        index = next(
            (i for i, word in enumerate(words) if word not in LABELS), len(words)
        )
        require(index <= 5, INVALID)
        if index == len(words):
            return
        body = " ".join(words[index:])
    require(not validation.ONLY.search(body), INVALID)
    explicit = filters(body)
    require(explicit and explicit.items() <= intent["params"].items(), INVALID)


def proposal(serial, rule):
    """Apply current validators and capabilities on review, save and every use."""
    require(set(rule) == {"version", "match", "pattern", "enabled", "intent"}, INVALID)
    require(re.fullmatch("[a-f0-9]{64}", rule["match"]), INVALID)
    require(type(rule["version"]) is int and rule["version"] == 1, INVALID)
    require(type(rule["enabled"]) is bool, INVALID)
    intent = rule["intent"]
    require(set(intent) == {"action", "params", "destination"}, INVALID)
    action, fields, ref = intent["action"], intent["params"], intent["destination"]
    require(action in ACTIONS and fields and fields.keys() <= FIELDS, INVALID)
    criteria = Criteria(**fields)
    require(all(v is not None and v != [] for v in fields.values()), INVALID)
    require(
        not criteria.category or criteria.category in proposals.CATEGORIES_BY_WORD,
        INVALID,
    )
    require(set(criteria.extensions) <= CATEGORY_BY_EXTENSION.keys(), INVALID)
    require(all(type(v) is not int or v < 2**53 for v in fields.values()), INVALID)
    require(
        any(
            key in fields
            for key in FIELDS - {"date_basis", "exclude_month", "exclude_year"}
        ),
        INVALID,
    )
    if sessions.current():
        # Revalidate stored templates before listing or using them. Only
        # enumerated categories and sources plus a small rank may be shared.
        pattern = safe_pattern(serial, rule["pattern"], intent)
        require(rule["match"] == match_key(serial, pattern), INVALID)
        require(fields.keys() <= {"category", "source", "largest", "latest"}, INVALID)
        require(criteria.category or criteria.source, INVALID)
        require(criteria.limit is None or criteria.limit <= 100, INVALID)
    else:
        check_pattern(serial, rule["pattern"], intent)
    tools = capabilities.catalog(connected=True, profile=True)
    name = "prepare" if action in proposals.OPERATIONS else action
    tool = tools[name]
    require(
        tools["files"]["available"]
        and tool["available"]
        and "criteria" in tool["inputs"],
        INVALID,
    )
    if action in proposals.OPERATIONS:
        require("operation" in tool["inputs"], INVALID)
    target = {}
    if ref is not None:
        require(action in {"copy", "move"} and ID.fullmatch(ref), INVALID)
        require("destination_alias" in tool["inputs"], INVALID)
        alias = destinations.read(serial)[ref]["name"]
        require(destinations.binding(serial, alias)["registration"] == ref, INVALID)
        target = {"destination_alias": alias}
    return proposals.edit(action, fields, Criteria(), destination=target)["proposal"]


ERRORS = (
    OSError,
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    IndexError,
    OptimizerError,
)


def check_local(local, result):
    """A new built-in interpretation cannot silently replace an older one."""
    if local and local.get("status") != "clarify":
        built_in = local.get("proposal", {})
        if "destination_alias" in result and "destination_alias" in built_in:
            require(
                result["destination_alias"].casefold()
                == built_in["destination_alias"].casefold(),
                INVALID,
            )
            built_in = {**built_in, "destination_alias": result["destination_alias"]}
        require(built_in == result, INVALID)


def lookup(serial, question, local):
    pattern = clarifications.clean(question)
    if sessions.current() and pattern not in PROFESSIONAL:
        return None
    match = match_key(serial, pattern)
    try:
        matches = [
            rule
            for rule in read(serial).values()
            if rule["match"] == match and rule["enabled"] is not False
        ]
        if not matches:
            return None
        require(len(matches) == 1, INVALID)
        rule = matches[0]
        require(
            safe_pattern(serial, pattern, rule["intent"]) == rule["pattern"], INVALID
        )
        result = proposal(serial, rule)
        check_local(local, result)
        return {"status": "proposed", "learned": True, "proposal": result}
    except ERRORS:
        return {"status": "clarify"}


def listing(serial, entries):
    rules = []
    for key, rule in entries.items():
        try:
            display = proposal(serial, rule)
            rules.append(
                dict(
                    id=key,
                    pattern=rule["pattern"],
                    enabled=rule["enabled"],
                    proposal=display,
                )
            )
        except ERRORS:
            # Even an obsolete entry must be removable. Never echo corrupted data.
            rules.append(dict(id=key, enabled=False, proposal=None))
    result = {"status": "phrases", "rules": rules}
    if sessions.current():
        result["patterns"] = PROFESSIONAL
    return result


def manage(serial, payload, confirm):
    session = sessions.current()
    if session:
        require(payload.get("scope") == "professional", INVALID)
        payload = {k: v for k, v in payload.items() if k != "scope"}
    else:
        require("scope" not in payload, INVALID)
    action = payload["action"]
    key = payload.get("id")
    entries = read(serial)
    if key is not None:
        require(key in entries, INVALID)
    if action in {"review", "save"}:
        require(
            payload.keys() <= {"action", "id", "pattern", "meaning", "review"}, INVALID
        )
        pattern = clarifications.clean(payload["pattern"])
        intent = (
            interpretation(serial, payload["meaning"])
            if payload.get("meaning")
            else entries[key]["intent"]
        )
        if key and entries[key]["pattern"] == pattern:
            masked, match = pattern, entries[key]["match"]
        else:
            masked, match = (
                safe_pattern(serial, pattern, intent),
                match_key(serial, pattern),
            )
        require(
            all(k == key or r["match"] != match for k, r in entries.items()), INVALID
        )
        rule = dict(
            version=1,
            pattern=masked,
            match=match,
            enabled=entries[key]["enabled"] if key else True,
            intent=intent,
        )
        display = proposal(serial, rule)
        if not pattern.startswith(MASK):
            check_local(proposals.local(pattern, Criteria(), 0), display)
        digest = transfer_plan.fingerprint(
            {
                "serial": serial,
                "session": session,
                "id": key,
                "previous": entries.get(key),
                "rule": rule,
                "display": display,
            }
        )
        if action == "review":
            return {
                "status": "review",
                "review": digest,
                "pattern": pattern,
                "interpretation": display,
            }
        require(confirm and payload.get("review") == digest, INVALID)
        entries[key or secrets.token_hex(16)] = rule
    elif action == "list":
        require(set(payload) == {"action"}, INVALID)
        return listing(serial, entries)
    else:
        require(
            confirm and set(payload) == {"action", "id"} and key in entries, INVALID
        )
        if action == "forget":
            del entries[key]
        else:
            require(action in {"enable", "disable"}, INVALID)
            proposal(serial, entries[key])
            entries[key]["enabled"] = action == "enable"
    transfer_plan.write_json(registry(serial), entries)
    return listing(serial, entries)
