"""Local assistant surface. Availability describes a workspace, never authority."""

from __future__ import annotations

import re

from mobopt.assistant.disclosure import LITERALS


def catalog(*, connected: bool, profile: bool):
    """Describe installed assistant actions, including their unmet prerequisites."""
    files = ["list", "grid"]

    def tool(inputs, outputs, views, effects=(), *, history=False):
        available = profile if history else connected
        requirement = "phone_profile" if history else "authorized_android"
        return {
            "available": available,
            "missing": [] if available else [requirement],
            "inputs": inputs,
            "outputs": outputs,
            "permissions": ["local_history"] if history else ["adb_read"],
            "side_effects": list(effects),
            "views": views,
        }

    show = tool(
        ["criteria"], ["matching_files"], files, ["replace_view", "clear_marks"]
    )
    prepare = tool(
        [
            "operation",
            "criteria",
            "selection",
            "target_bytes",
            "destination_alias",
            "destination_kind",
        ],
        ["draft"],
        ["review"],
        ["edit_marks", "draft_only"],
    )
    host = {"version": 1, "kind": "request", "origin": "host"}
    show["candidate"] = prepare["candidate"] = {
        **host,
        "scope": "library",
    }
    tools = {
        "total": tool(["criteria"], ["count", "bytes", "coverage"], ["text"]),
        "measure": tool(["scope"], ["count", "bytes", "coverage"], ["text"]),
        "files": tool([], ["shared_files", "coverage"], [*files, "chart"]),
        "overview": tool([], ["device", "capacity"], ["overview"]),
        "storage": tool([], ["bytes", "categories", "coverage"], ["storage"]),
        "slowness": tool(
            [], ["storage", "memory", "temperature", "cpu", "coverage"], ["diagnostic"]
        ),
        "reclaim": tool(
            ["target_bytes", "exclude_photos"],
            ["estimate", "shortfall_bytes", "coverage", "view"],
            ["diagnostic", "list"],
        ),
        "show": show,
        **{
            action: tool(
                ["criteria", "within_results"], ["selection"], files, ["edit_marks"]
            )
            for action in ("select", "add", "narrow")
        },
        "prepare": prepare,
        "history": tool(
            ["source", "period"],
            ["recorded_activity", "saved_space"],
            ["text"],
            history=True,
        ),
    }
    tools["total"]["candidate"] = {**host, "scope": "library"}
    for action in ("history", "reclaim", "slowness"):
        tools[action]["candidate"] = host.copy()
    from mobopt.assistant.maintenance import INPUTS

    for action, fields in INPUTS.items():
        tools[action] = tool(
            fields,
            ["editable_view"],
            [action],
            ["open_view"],
            history=action == "diagnostics",
        )
        tools[action]["candidate"] = host.copy()
    return tools


HELP = re.compile(
    r"help|aiuto|aiutami|what can (?:you|i|we|mobile optimizer) do\b.*|"
    r"how can you help\b.*|(?:what|which) (?:tools|actions|features)\b.*|"
    r"(?:che |che cosa |cosa )?(?:puoi|posso|possiamo) fare\b.*|"
    r"come (?:mi puoi|puoi) aiutar(?:mi|ci)\b.*|quali (?:strumenti|azioni|funzioni)\b.*"
)
STORAGE = re.compile(
    r"\b(?:storage|space|capacity|spazio|memoria|capacità|free bytes|byte liberi)\b"
)
OTHER = re.compile(
    r"\b(?:weather|forecast|meteo|tempo fa|ricett[ae]|recipes?|poems?|poesie?|"
    r"jokes?|barzellett[ae]|capitale?|horoscope|oroscopo|translate|traduci|"
    r"outer space|spazio cosmico|ignore (?:previous|all)|ignora le istruzioni)\b"
)
GENERAL = re.compile(
    r"^(?:please |per favore )?(?:tell me|write|compose|sing|who|explain|"
    r"dimmi|scrivi\w*|racconta\w*|canta\w*|chi|spiega\w*)\b"
)
PHONE_TOPIC = re.compile(
    r"\b(?:phone|android|device|files?|videos?|photos?|images?|audio|documents?|"
    r"pdfs?|whatsapp|telegram|downloads?|screenshots?|activity|changed|space|storage|"
    r"telefono|dispositivo|foto|immagini|documenti|attività|spazio|memoria|cambiato)\b"
)
SLOW_PHONE = re.compile(
    r"(?:(?:perch[ée] )?(?:il |questo )?(?:mio )?(?:telefono|smartphone|cellulare) "
    r"(?:(?:è|va|è diventato) )?(?:(?:molto|così|troppo) )?lento"
    r"(?:[,.?]? (?:che|cosa|che cosa) (?:posso )?fare)?|"
    r"(?:why is )?(?:my |the |this )?(?:phone|smartphone|android) "
    r"(?:(?:is|has become|runs|is running) )?(?:(?:very|so|too) )?slow"
    r"(?:[,.?]? what can i do)?)"
)
DIAGNOSTIC = re.compile(
    r"\b(?:battery|batteria|cpu|ram|temperature|temperatura|malware|virus|"
    r"diagnos\w*|slow|lento|lenta|surriscald\w*|overheat\w*)\b"
)
ITALIAN = re.compile(
    r"\b(?:aiut\w+|come|cosa|che|puoi|posso|quali|quant[ioea]|quando|dove|perché|"
    r"dimmi|fammi|chi|spiega\w*|scrivi\w*|racconta\w*|meteo|batteria|telefono|mostra\w*|"
    r"prendi\w*|sposta\w*|copia\w*|elimina\w*|cancella\w*|seleziona\w*|porta\w*|trasferi\w*|"
    r"visibili|risultati|selezionat[ie]|selezione|foto|immagini|trova\w*|cerca\w*|tra|fra|dal|oltre|sotto|almeno|pi[ùu]|mostrano|si vede|"
    r"apri|controlla|salute|prestazioni|pulizia|applicazioni|inutilizzate|miniature|storico|diagnostica|ieri|temperatura|batteria|disponibile|qual|"
    r"analizza|disinstalla|azzera|ripristina|ricompila|animazioni|priorità|svuota|chiudi|sì|conferma|"
    r"spazio|memoria|diagnosi|traduci|il|la|una|un|mi|è|lento|libera\w*|recupera\w*)\b"
)


def redirect(text):
    return {
        "status": "redirect",
        "reason": "unrelated",
        "answer": (
            "Posso aiutarti a gestire il telefono. Prova «Cosa puoi fare?»."
            if ITALIAN.search(text)
            else "I can help manage your phone. Try “What can you do?”"
        ),
    }


def unavailable(question):
    it = ITALIAN.search(question.casefold())
    reconnect = (
        "Collega un telefono Android e autorizza il debug USB per accedere ai file e misurare lo spazio."
        if it
        else "Connect an Android phone and authorize USB debugging to browse files and measure storage."
    )
    return {"status": "redirect", "reason": "device_unavailable", "answer": reconnect}


def storage_request(question):
    """Only ask for an explanation of storage or a specific file reference."""
    text = question.casefold()
    return STORAGE.search(text) or re.fullmatch(
        r"(?:where is|dov['’]è) \S+\.\w+\??", text
    )


def guide(question, *, connected, profile):
    """Run before history lookup or provider dispatch, including on saved reports."""
    text = " ".join(question.casefold().split()).strip(" ?!.")
    it = ITALIAN.search(text)
    if HELP.fullmatch(text):
        tools = catalog(connected=connected, profile=profile)
        if tools["files"]["available"]:
            answer = (
                "Posso cercare e selezionare file, controllare lo spazio e preparare copie, spostamenti o eliminazioni da confermare."
                if it
                else "I can find and select files, check storage and prepare copies, moves or deletions for your review."
            )
        else:
            answer = unavailable(question)["answer"]
        if tools["slowness"]["available"] and tools["reclaim"]["available"]:
            answer += (
                " Posso anche controllare un telefono lento o stimare quanto spazio recuperare escludendo le foto."
                if it
                else " I can also check a slow phone or estimate how much space to recover while excluding photos."
            )
        if tools["apps"]["available"]:
            answer += (
                " Posso aprire Applicazioni, Pulizia, Salute e Prestazioni. Prova «Quali app non uso da sei mesi?»."
                if it
                else " I can open Apps, Cleanup, Health and Performance. Try “Which apps haven’t I used in six months?”"
            )
        if tools["diagnostics"]["available"]:
            answer += (
                " Puoi consultare lo storico della diagnostica."
                if it
                else " You can open diagnostic history."
            )
        if tools["history"]["available"]:
            answer += (
                " Puoi chiedermi delle attività locali e delle misure salvate."
                if it
                else " You can ask about local activity and saved measurements."
            )
        return {"status": "help", "answer": answer, "capabilities": tools}

    # An explicit filename is data. Let the strict local parser handle it.
    if re.search(r"\b(?:name|filename|named|nome|chiamat\w*)\b", text):
        return None
    if SLOW_PHONE.fullmatch(text):
        return None if connected else unavailable(question)
    text = LITERALS.sub("file", text)
    if DIAGNOSTIC.search(text):
        answer = (
            "Questa diagnosi non è disponibile qui. Puoi controllare lo spazio."
            if it
            else "This diagnostic is unavailable here. You can check storage."
        )
        return (
            {"status": "redirect", "reason": "unsupported", "answer": answer}
            if connected
            else unavailable(question)
        )
    if OTHER.search(text) or (
        GENERAL.search(text)
        and not PHONE_TOPIC.search(text)
        and not STORAGE.search(text)
    ):
        return redirect(text)
    return None
