"""Minimize provider input. Only routine phone questions skip a second prompt."""

from __future__ import annotations

import hashlib
import json
import re

from mobopt import sessions
from mobopt.assistant.network import Failure, valid_model

# Unknown words require review even when the detectors below miss a name.
ROUTINE = frozenset(
    """
    how what which why when do did i my have had can you please show me find
    select mark sort sorted by size order first last one two three four five ten
    all only the of on in from and or is it are was there a an to for at this
    more less over under than larger smaller most least largest newest latest
    free left remaining total available used full space storage capacity percent
    percentage phone android memory much many explain breakdown categories files
    category still am running out take taking up uses using each phone's
    file photos photo images image pictures videos video audio documents archives
    screenshots camera downloads whatsapp telegram pdf zip
    quanto quanta quanti quante quale quali cosa come perché quando ho avevo mi
    puoi per favore mostra mostrami trova cerca seleziona ordina ordinati per
    dimensione primi ultimi ultime uno due tre quattro cinque dieci tutti tutte solo
    il lo la le gli di del della dei delle da dal dalla sul sullo sulla nel nella
    e o è sono era c'è al alla mio mia questo più meno oltre sopra sotto grandi
    piccoli recenti libero libera disponibile rimasto rimane resta totale usato
    occupato pieno spazio memoria capacità percentuale telefono spiega spiegami
    categorie foto immagini documenti archivi schermate fotocamera
    che occupa occupano ancora rimangono restano uso usa usano categoria
    byte bytes b kb mb gb tb kib mib gib tib
    """.split()
)

# These are never eligible for disclosure, even with explicit consent.
BLOCKED = re.compile(
    r"[/\\\r\n\t]|\b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-|AKIA[0-9A-Z]{16})"
    r"|\b(?:bearer|password|passphrase|api[ _-]?key|chiave api|token|secret|pin|"
    r"imei|authorization|private key|(?:access|refresh|id)[ _-]?token|client[ _-]?secret)\b"
    r"|\b(?:user|assistant|system|utente|assistente)\s*:",
    re.I,
)
LITERALS = re.compile(
    r'"[^"]+"|“[^”]+”|«[^»]+»|(?<!\w)\'[^\']+\'(?!\w)'
    r"|\S+@\S+"  # email or account
    r"|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"  # Italian tax code
    r"|\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"  # IBAN
    r"|(?<!\w)\+?\d(?:[ ().-]*\d){6,}(?!\w)"  # phone or long ID
    r"|(?<!\S)(?!\d+[.]\d+\b)\S+[.][^\s.,?!]+",  # filenames, including uncommon suffixes
    re.I,
)


def permitted_question(question, payload):
    """The original literals remain in the local request, never in the prompt."""
    report = payload["report"]
    key = payload.get("api_key")
    model = payload.get("model")
    if model is not None and not valid_model(model):
        raise Failure("rejected")
    for value in (question, model or ""):
        serial = report.get("serial")
        if (
            BLOCKED.search(value)
            or (key and key in value)
            or (serial and serial.casefold() in value.casefold())
        ):
            raise Failure("private")

    criteria = payload.get("criteria") or {}
    for name, placeholder in (
        (report.get("phone_name"), "[phone]"),
        (report.get("phone_model"), "[phone]"),
        (criteria.get("name"), "[name]"),
    ):
        if name:
            question = re.sub(
                r"(?<!\w)" + re.escape(name) + r"(?!\w)",
                placeholder,
                question,
                flags=re.I,
            )
    refs = {}

    def reference(match):
        if re.fullmatch(r"[12]\d{3}-\d{2}-\d{2}", match[0]):
            return match[0]
        return refs.setdefault(match[0], f"[local-{len(refs) + 1}]")

    return LITERALS.sub(reference, question)


def routine(text):
    words = re.sub(r"[\s,.?!%]+", " ", text.casefold()).split()
    return bool(words) and all(
        word in ROUTINE
        or re.fullmatch(r"[0-9]{1,4}(?:[kmgt]i?b)?|[12]\d{3}-\d{2}-\d{2}", word)
        for word in words
    )


def preview(args, payload, shared, prompt, recipient, *, schema=None):
    """Rebuild the exact request on every submission, including a retry."""
    question = payload["question"]
    model = payload.get("model")
    if (
        args.confirm
        and payload.get("consent") is None
        and shared["question"] == question.strip()
        and routine(shared["question"])
    ):
        return None

    # Bind local references to the original question as well as the actual
    # outgoing prompt. Neither the digest nor the original goes to the provider.
    binding = [
        sessions.current(),
        args.provider,
        recipient,
        args.billing,
        model,
        args.step,
        payload["report"].get("serial"),
        question,
        prompt,
        schema,
        payload.get("token_limit"),
        payload.get("budget"),
        payload.get("api_key") if args.billing == "api" else None,
    ]
    disclosure_id = hashlib.sha256(json.dumps(binding).encode()).hexdigest()
    if args.confirm and payload.get("consent") == disclosure_id:
        return None
    return {
        "status": "preview",
        "recipient": recipient,
        "model": model,
        "shared": shared,
        "disclosure_id": disclosure_id,
    }
