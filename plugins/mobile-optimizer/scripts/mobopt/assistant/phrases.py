"""Explicit, exact phrases for independent file queries. Never retain a plan."""

from __future__ import annotations

import json
import re
import secrets
from collections import Counter

from mobopt import destinations, runlog, sessions, transfer_plan
from mobopt.android.file_filters import Criteria
from mobopt.android.files import CATEGORY_BY_EXTENSION
from mobopt.assistant import (
    candidates,
    capabilities,
    clarifications,
    disclosure,
    meaning,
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
UNAVAILABLE = (
    "I couldn't verify this saved phrase. Check the destination in Settings "
    "or forget the shortcut and review its meaning again."
)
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
            registry(serial).read_bytes(), object_pairs_hook=candidates.unique_keys
        )
    except FileNotFoundError:
        return {}
    require(
        isinstance(entries, dict) and all(ID.fullmatch(key) for key in entries), INVALID
    )
    return entries


def interpretation(serial, text):
    # A reviewed novel category can be offered as typed search filters.
    # Never carry a review token, old view, operation or personal name over.
    if isinstance(text, dict):
        require(not sessions.current() and set(text) == {"criteria"}, INVALID)
        candidates.criteria(text["criteria"])
        return dict(action="show", params=text["criteria"], destination=None)
    require(isinstance(text, str) and 0 < len(text) <= 320, INVALID)
    action, body = proposals.verb(proposals.sentence(text))
    body, target = proposals.transfer_target(action, body)
    require(action in ACTIONS and not validation.ONLY.search(body.casefold()), INVALID)
    fields = meaning.filters(body)
    require(fields, INVALID)
    intent = dict(action=action, params=fields, destination=None)
    if target:
        alias = target["destination_alias"]
        kind = target.get("destination_kind")
        intent["destination"] = destinations.binding(serial, alias, kind)[
            "registration"
        ]
        if kind:
            # Retain only public vocabulary, so a second registration of
            # the same kind becomes ambiguous on the next use.
            intent["generic"] = alias.casefold()
    return intent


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


def masked_category(body, intent):
    """Keep the original bounds, hiding the single word taught as a file type."""
    evidence = meaning.inspect(body)
    if not evidence or len(evidence[1]) != 1 or "category" in evidence[0]:
        return None
    word = evidence[1][0]
    fields = intent["params"]
    require(
        intent["action"] == "show"
        and "category" in fields
        and word not in RESERVED
        and re.fullmatch(r"[a-zàèéìòù]{3,24}", word)
        and re.search(rf"\b(?:{word} files?|file {word})\b", body)
        and not validation.ONLY.search(body)
        and meaning.check(body, fields) == "review",
        INVALID,
    )
    return word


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
    action, description = proposals.verb(proposals.sentence(pattern))
    if action == "show" and description != pattern:
        if unknown := masked_category(description, intent):
            return re.sub(rf"\b{unknown}\b", MASK, pattern)
    if description != pattern or meaning.filters(pattern):
        _, target = proposals.transfer_target(action, description)
        require(not target or "destination_kind" in target, INVALID)
        parsed = interpretation(serial, pattern)
        if "generic" not in intent:  # Older v1 bindings kept only the registration.
            parsed.pop("generic", None)
        require(parsed == intent, INVALID)
        return pattern
    require(re.fullmatch("[a-zàèéìòù]{3,24}", word) and body, INVALID)
    require(
        word not in RESERVED | disclosure.ROUTINE
        and not meaning.CONFLICT.search(word)
        and not proposals.EXCLUDE.match(pattern)
        and not proposals.RANK.search(word),
        INVALID,
    )
    if clarifications.TRANSFER.fullmatch(pattern):
        require(intent["action"] in {"copy", "move"}, INVALID)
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
            require("destination_kind" in target, INVALID)
            ref = destinations.binding(
                serial, target["destination_alias"], target.get("destination_kind")
            )["registration"]
            require(ref == intent["destination"], INVALID)
    elif MASK in pattern:
        # A masked term is never a wildcard. Lookup verifies the fingerprint
        # and rechecks the real word. Edits must retain every remaining bound.
        require(pattern.count(MASK) == 1, INVALID)
        category = intent["params"]["category"]
        sample = pattern.replace(MASK, proposals.CATEGORIES_BY_WORD[category][0])
        require(safe_pattern(serial, sample, intent) == sample, INVALID)
        return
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
    explicit = meaning.filters(body)
    require(explicit and explicit.items() <= intent["params"].items(), INVALID)


def proposal(serial, rule):
    """Apply current validators and capabilities on review, save and every use."""
    require(set(rule) == {"version", "match", "pattern", "enabled", "intent"}, INVALID)
    require(re.fullmatch("[a-f0-9]{64}", rule["match"]), INVALID)
    require(type(rule["version"]) is int and rule["version"] == 1, INVALID)
    require(type(rule["enabled"]) is bool, INVALID)
    intent = rule["intent"]
    require(set(intent) - {"generic"} == {"action", "params", "destination"}, INVALID)
    action, fields, ref = intent["action"], intent["params"], intent["destination"]
    require(action in ACTIONS, INVALID)
    criteria = candidates.criteria(fields)
    require(
        not criteria.category or criteria.category in proposals.CATEGORIES_BY_WORD,
        INVALID,
    )
    require(set(criteria.extensions) <= CATEGORY_BY_EXTENSION.keys(), INVALID)
    require(
        fields.keys() - {"date_basis", "exclude_month", "exclude_year"},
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
        if MASK not in rule["pattern"]:
            require(rule["match"] == match_key(serial, rule["pattern"]), INVALID)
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
    if ref is not None or "generic" in intent:
        require(action in {"copy", "move"} and ID.fullmatch(ref), INVALID)
        require("destination_alias" in tool["inputs"], INVALID)
        alias = destinations.read(serial)[ref]["name"]
        kind = None
        if "generic" in intent:
            require("destination_kind" in tool["inputs"], INVALID)
            alias = intent["generic"]
            kind = destinations.LABELS[alias]
        binding = destinations.resolve(serial, alias, kind)
        require(binding["registration"] == ref, INVALID)
        target = {"destination_alias": binding["name"]}
    return proposals.edit(action, fields, Criteria(), destination=target)["proposal"]


ERRORS = (
    OSError,
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    IndexError,
    RecursionError,
    OptimizerError,
)


def check_local(serial, local, result):
    """A new built-in interpretation cannot silently replace an older one."""
    if local and local.get("status") != "clarify":
        built_in = local.get("proposal", {})
        if "destination_alias" in result and "destination_alias" in built_in:
            built_in = built_in.copy()
            target = destinations.binding(
                serial,
                built_in["destination_alias"],
                built_in.pop("destination_kind", None),
            )
            require(target["name"] == result["destination_alias"], INVALID)
            built_in["destination_alias"] = target["name"]
        require(built_in == result, INVALID)


def active_match(rule):
    if isinstance(rule, dict) and rule.get("enabled") is not False:
        key = rule.get("match")
        if isinstance(key, str):
            return key
    return None


def lookup(serial, question, local):
    pattern = clarifications.clean(question)
    if sessions.current() and pattern not in PROFESSIONAL:
        return None
    match = match_key(serial, pattern)
    try:
        matches = [
            rule for rule in read(serial).values() if active_match(rule) == match
        ]
        if not matches:
            return None
        require(len(matches) == 1, INVALID)
        rule = matches[0]
        require(
            safe_pattern(serial, pattern, rule["intent"]) == rule["pattern"], INVALID
        )
        result = proposal(serial, rule)
        check_local(serial, local, result)
        return {"status": "proposed", "learned": True, "proposal": result}
    except ERRORS:
        answer = (
            "Non riesco a verificare la frase salvata. Controlla la destinazione nelle "
            "impostazioni o dimentica la scorciatoia e verificane di nuovo il significato."
            if clarifications.italian(question)
            else UNAVAILABLE
        )
        return {"status": "clarify", "reason": "unverified_meaning", "answer": answer}


def listing(serial, entries):
    rules = []
    matches = Counter(active_match(rule) for rule in entries.values())
    for key, rule in entries.items():
        try:
            require(matches[rule["match"]] <= 1, INVALID)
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
            rules.append(dict(id=key, enabled=False, proposal=None, reason=UNAVAILABLE))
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
        require(
            isinstance(payload["pattern"], str) and payload["pattern"].isprintable(),
            INVALID,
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
            all(
                k == key or not isinstance(r, dict) or r.get("match") != match
                for k, r in entries.items()
            ),
            INVALID,
        )
        rule = dict(
            version=1,
            pattern=masked,
            match=match,
            enabled=entries[key]["enabled"] if key else True,
            intent=intent,
        )
        display = proposal(serial, rule)
        if MASK not in pattern:
            check_local(serial, proposals.local(pattern, Criteria(), 0), display)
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
