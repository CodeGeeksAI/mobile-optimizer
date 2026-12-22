"""Turn text into editable criteria. Nothing here opens a device or a plan."""

from __future__ import annotations

import calendar
import re
from dataclasses import replace

from mobopt import destinations
from mobopt.android.file_filters import Criteria
from mobopt.assistant import clarifications, formats, meaning, space_goal, totals

DATE_BASIS = re.compile(r"\b(modified|modificat[ie]|taken|scattat[ie])\b")
MONTHS = (
    "january february march april may june july august september october november december",
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre",
)
MONTH = {word: i for names in MONTHS for i, word in enumerate(names.split(), 1)}
CATEGORIES_BY_WORD = {
    "photo": ("photo", "photos", "foto", "fotografie", "fotografia"),
    "camera-photo": ("camera-photo", "scatti"),
    "chat-photo": ("chat-photo",),
    "image": ("image", "images", "pictures", "immagini", "immagine"),
    "media": ("media", "multimediali"),
    "video": ("video", "videos", "filmati", "filmato"),
    "screenshot": ("screenshot", "screenshots", "schermate", "schermata"),
    "document": ("documents", "document", "documenti", "documento"),
    "audio": ("audio",),
    "apk": ("apk",),
}
VERBS = {
    # Correct only known harmless search typos. Operations must always be explicit.
    "show": r"show(?: me)?|shwo|find(?: me)?|search for|browse|display|list|"
    r"mostra(?:mi|re)?|mostarmi|mostrarmi|mosrtami|mostami|"
    r"trova(?:mi|re)?|cerca(?:mi|re)?|fammi vedere|fai vedere|vedere|mi mostri|"
    r"ci sono|ho dei|quali sono|which(?: are)?|what are|are there(?: any)?|do i have(?: any)?",
    "select": r"select|mark|seleziona(?:mi|re|rmi)?|segna(?:mi|re)?",
    "add": r"add|aggiungi(?:mi)?",
    "narrow": r"keep only|narrow to|filter(?: by| to)?|tieni solo|mantieni solo|filtra(?:mi|re)?",
    "move": r"move|mi sposti|sposta(?:mi|re|rmi)?|prepare (?:a )?move|prepara (?:lo )?spostamento",
    "copy": r"copy|mi copi|copia(?:mi|re|rmi)?|prepare (?:a )?copy|prepara (?:(?:una|la) )?copia",
    "delete": r"delete|elimina(?:mi|re)?|cancella(?:mi|re)?|prepare (?:a )?deletion|prepara (?:l')?eliminazione",
}
OPERATIONS = {"copy", "move", "delete"}
FILE_TOPIC = re.compile(
    r"\b(?:files?|videos?|clips?|filmat[oi]|photos?|images?|pictures?|screenshots?|"
    r"foto|immagini|whats ?app|telegram|downloads?|documents?|documenti|audio)\b"
)
WITHIN_RESULTS = re.compile(
    r"\b(?:(?:fra|tra) quest[ie]|(?:among|within|of|from) these)(?: (?:results|risultati))?\b",
    re.I,
)


def proposed(action, **fields):
    return {"status": "proposed", "proposal": {"action": action, **fields}}


def verb(text):
    if match := totals.TOTAL.fullmatch(text):
        return "total", match[1] or ""
    for action, pattern in VERBS.items():
        if match := re.match(rf"(?:{pattern}) (.+)", text, re.I):
            return action, match[1]
    return "show", text


QUOTED = re.compile(r"""("[^"]+"|“[^”]+”|«[^»]+»|'[^']+')""")


def sentence(question):
    # Whitespace inside a quoted filename can distinguish different files.
    chunks = QUOTED.split(question)
    text = (
        "".join(
            part if i % 2 else re.sub(r"\s+", " ", part)
            for i, part in enumerate(chunks)
        )
        .strip()
        .rstrip("?!.")
    )
    # A leading destination can precede both the polite form and the verb.
    if match := FRONT_TARGET.match(text):
        text = text[match.end() :] + " " + match[0].rstrip(" ,")
    text = re.sub(
        r"^(?:(?:please|per favore|can you|could you|would you|i want to|"
        r"puoi|potresti|mi puoi|mi fai|vorrei|voglio),? )+",
        "",
        text,
        flags=re.I,
    )
    if not re.search(r"\b(?:name|filename|named|nome|chiamat\w*)\b", text, re.I):
        text = re.sub(r",? (?:please|per favore)$", "", text, flags=re.I)
    return re.sub(
        r"^(sposta|copia|elimina|cancella)(?:me)?l[ie]\b",
        r"\1 questi",
        text,
        flags=re.I,
    )


# A destination is a label, never a path. Only the user's registry can
# resolve it to a folder. Quotes distinguish longer names from conditions.
TO = r"(?:(?:to|onto|on) (?:the |my |a )?|(?:sul(?:la)?|al(?:la)?|su) (?:mio |mia )?)"
LABEL = r'(?:"[\w][\w -]{0,47}"|“[\w][\w -]{0,47}”|«[\w][\w -]{0,47}»)'
# In front of a noun phrase only a known kind or a quoted label has a
# reliable end. Keep supporting arbitrary short aliases at the end.
TARGET = rf"(?:{LABEL}|{'|'.join(destinations.LABELS)})"
FRONT_TARGET = re.compile(rf"^{TO}({TARGET}),? ", re.I)
DESTINATION = re.compile(
    rf"(?:^| ){TO}({LABEL}|"
    r"[^\W\d_][\w-]*(?: (?:di |of )?[^\W\d_][\w-]*)?)"
    r"(?=$| (?:and|e|ed) (?:delete|elimina|cancella) )",
    re.I,
)
# These words can restrict the files or change the operation. Require quotes
# if they are genuinely part of a folder name.
RESERVED = (
    frozenset(
        "or oppure o and e ed non no not never solo only tranne except excluding "
        "senza without anche also prima dopo before after da dal from to su sul sulla "
        "oltre sotto over under ieri oggi domani yesterday today tomorrow now ora "
        "estate summer whatsapp telegram downloads camera telefono phone".split()
    )
    | MONTH.keys()
)


def transfer_target(action, target):
    if action not in {"copy", "move"}:
        return target, {}
    match = FRONT_TARGET.match(target) or DESTINATION.search(target)
    if not match or any(
        q.start() < match.start() < q.end() for q in QUOTED.finditer(target)
    ):
        return target, {}
    alias = match[1].strip('"“”«»')
    if len(alias) > 48:
        return target, {}
    if alias == match[1]:
        for word in alias.casefold().split():
            if word in RESERVED or any(
                re.fullmatch(VERBS[op], word) for op in OPERATIONS
            ):
                return target, {}
    rest = (target[: match.start()] + target[match.end() :]).strip()
    destination = {"destination_alias": alias}
    if alias == match[1] and (kind := destinations.LABELS.get(alias.casefold())):
        destination["destination_kind"] = kind
    return rest, destination


def literal(text):
    """Only explicit name syntax is a literal. 'With the sea' is not a name."""
    # Only a quoted name has an unambiguous end before more conditions.
    value = r"""("[^"]+"|'[^']+'|“[^”]+”|«[^»]+»|[^\s"'“”«»]+$)"""
    patterns = [
        (
            True,
            rf"(?:named(?: exactly)?|with (?:the )?exact (?:file)?name|chiamat[ioe](?: esattamente)?|con (?:il )?nome esatto) {value}",
        ),
        (
            False,
            r"""(?:with|containing|con|che hanno|that have) ("[^"]+"|'[^']+'|“[^”]+”|«[^»]+»|[^\s"'“”«»]+) """
            r"(?:in (?:the |their |its )?(?:file)?name|nel nome(?: del file)?)",
        ),
        (
            False,
            rf"(?:(?:whose |with (?:a |the )?)?(?:file)?name (?:contains|containing)|(?:il cui |con (?:il )?)nome (?:che )?contiene|con (?:il )?nome) {value}",
        ),
    ]
    for exact, pattern in patterns:
        if match := re.search(r"\b" + pattern + r"(?= |$)", text, re.I):
            name = match[1]
            if name[0] in ('"', "'", "“", "«"):
                name = name[1:-1]
            if (
                name.strip()
                and len(name) <= 255
                and not re.search(r"[/\\\x00-\x1f]", name)
            ):
                return (text[: match.start()] + text[match.end() :]).strip(), {
                    "name": name,
                    "exact_name": exact,
                }
    return text, {}


COUNTS = {
    word: n
    for words in (
        "one two three four five six seven eight nine ten",
        "uno due tre quattro cinque sei sette otto nove dieci",
    )
    for n, word in enumerate(words.split(), 1)
}
COUNT = r"(?:[1-9][0-9]{0,3}|" + "|".join(COUNTS) + ")"
LIMIT = re.compile(rf"(?<!\S){COUNT}(?!\S)")
RANK = re.compile(
    r"(?<!\S)(?:(?P<latest>ultim[ei]|latest|last|newest|most recent(?:ly)?|recent|"
    r"pi[uù] (?:recenti|di recente)|recenti)"
    r"|largest|biggest|pi[uù] (?:grandi|pesanti)"
    r"|che (?:occupano|prendono|si mangiano) pi[uù] (?:spazio|memoria)"
    r"|(?:that )?(?:take up|taking up|occupy|use) the most (?:space|storage)"
    r"|(?P<by_size>by size|per dimension[ei]|per peso))(?!\S)"
)
TOP = re.compile(r"(?<!\S)(?:top|prim[ie])(?!\S)")
EXCLUDE = re.compile(
    r"(?<!\S)(?:exclude|excluding|except|skip|without|escludi|escludendo|esclus[oi]|"
    r"tranne|eccetto|togli|senza|non includere) "
    r"(?:(?:the year|the month of|il mese di|il|anche il) )?(\w+)(?!\S)"
)


def exclusion(word):
    if word in MONTH:
        return {"exclude_month": MONTH[word]}
    if re.fullmatch(r"(?:19|20)[0-9]{2}", word):
        return {"exclude_year": int(word)}
    return {}


def ranking(text, fields, issue):
    """Match the order independently of its count, after size and exclusion."""
    rank = RANK.search(text)
    if not rank:
        return text
    top = TOP.search(text)
    if rank["by_size"] and not top:
        return None  # Direction is unknown. A provider may resolve extra wording.
    counts = [
        match
        for match in LIMIT.finditer(text)
        if not re.fullmatch(r"(?:19|20)[0-9]{2}", match[0])
    ]
    if (
        len(counts) > 1
        or RANK.search(text, rank.end())
        or fields.keys() & {"largest", "latest"}
    ):
        issue.update(reason="incompatible")
        return None
    if not counts:
        issue.update(reason="incomplete", missing="limit")
        return None
    number = counts[0][0]
    key = "latest" if rank["latest"] else "largest"
    fields[key] = int(number) if number.isdigit() else COUNTS[number]
    rest = text[: counts[0].start()] + text[counts[0].end() :]
    return TOP.sub("", RANK.sub("", rest, count=1), count=1)


def search_scope(text):
    text = re.sub(
        r" (?:sul (?:mio )?telefono|on (?:my |the )?phone)$", "", text, flags=re.I
    )
    return re.sub(r"\b(?:su|on) (?=whats ?app\b|telegram\b)", "", text, flags=re.I)


def simple_filters(text, fields, *, issue=None):
    """Consume the complete phrase or decline it, never drop an unknown condition."""
    unknown = []
    found = filter_terms(text, fields, {} if issue is None else issue, unknown)
    return None if unknown else found


def filter_terms(text, fields, issue, unknown):
    """Collect recognized constraints even when other terms need interpretation."""
    normalized = text.casefold().replace("’", "'").replace("dell'", "")
    normalized = re.sub(
        rf"\b(?:mese di|month of) (?=(?:{'|'.join(MONTH)})\b)", "", normalized
    )
    normalized = re.sub(
        r"\b(?:camera (?:shots|photos)|foto (?:della |dalla )?fotocamera)\b",
        "camera-photo",
        normalized,
    )
    normalized = re.sub(
        r"\b(?:chat photos|foto (?:delle |dalle |di )?chat)\b", "chat-photo", normalized
    )
    normalized = re.sub(r"\bwhats ?app business\b", "whatsapp-business", normalized)
    normalized = re.sub(r"\b(?:whats app|whatsap|whastapp)\b", "whatsapp", normalized)
    normalized = re.sub(
        r"\b(?:screen shots?|screeshots?|schermate dello schermo)\b",
        "screenshot",
        normalized,
    )
    normalized = re.sub(r"\bl'(?=estate|ultim)", "", normalized)
    normalized = re.sub(
        r"\b(foto|photos?) (?:tranne|senza|excluding|except|without) (?:gli |the )?screenshots?\b",
        r"\1",
        normalized,
    )  # The photo category already excludes screen captures.
    if match := EXCLUDE.search(normalized):
        if not (removed := exclusion(match[1])):
            return None
        if fields.keys() & removed.keys():
            return None
        fields.update(removed)
        normalized = (
            normalized[: match.start()].rstrip(" ,") + normalized[match.end() :]
        )
    if len(MONTH.keys() & set(normalized.split())) > 1:
        issue.update(reason="incompatible")
        return None
    normalized = ranking(formats.extract(normalized, fields), fields, issue)
    if normalized is None:
        return None
    # Recording means camera capture, not when a video arrived in chat or Downloads.
    normalized, recorded = re.subn(
        r"\b(?:(?:video|filmati) registrati|(?:video|filmato) registrato|recorded videos?)\b",
        "video",
        normalized,
    )
    basis = DATE_BASIS.search(normalized)
    if basis:
        if (
            DATE_BASIS.search(normalized, basis.end())
            or not normalized[basis.end() :].strip()
        ):
            return None
        normalized = normalized[: basis.start()] + normalized[basis.end() :]
    words = normalized.split()
    ignored = (
        "all everything files file the my from in for of during only "
        "tutti tutte tutto le i gli il la lo dei delle degli mie miei da di del dello della "
        "nel nella solo"
    ).split()
    month = None
    summer = False
    year = None
    for word in words:
        category = next(
            (key for key, names in CATEGORIES_BY_WORD.items() if word in names), None
        )
        if category and "category" not in fields:
            fields["category"] = category
        elif (
            word in ("whatsapp", "whatsapp-business", "telegram", "downloads")
            and "source" not in fields
        ):
            fields["source"] = word
        elif word in ("summer", "estate") and not summer and not month:
            summer = True
        elif word in MONTH and not summer and not month:
            month = MONTH[word]
        elif re.fullmatch(r"(?:19|20)[0-9]{2}", word) and not year:
            year = word
        elif category or word in MONTH or YEAR.fullmatch(word):
            return None  # Never collapse two file types or calendar periods.
        elif word not in ignored:
            unknown.append(word)
    if (summer or month) and not year:
        issue.update(reason="incomplete", missing="year")
        return None
    if year:
        if "date_from" in fields or "date_to" in fields:
            return None
        start = month or (6 if summer else 1)
        end = month or (8 if summer else 12)
        last = calendar.monthrange(int(year), end)[1]
        fields.update(
            date_from=f"{year}-{start:02}-01", date_to=f"{year}-{end:02}-{last}"
        )
    if recorded:
        if recorded != 1 or basis or "source" in fields or "date_basis" in fields:
            return None
        fields.update(source="camera", date_basis="capture")
    if basis:
        if "date_from" not in fields:
            return None
        fields["date_basis"] = (
            "modified" if basis[1].startswith("modifi") else "capture"
        )
    if (
        fields.get("source") in {"whatsapp", "whatsapp-business", "telegram"}
        and "date_from" in fields
    ):
        fields.setdefault("date_basis", "app-file")
    return fields


def compatible(current, fields):
    """Refinement may tighten bounds but cannot replace earlier constraints."""
    for key in ("category", "source", "exclude_year", "exclude_month"):
        if key in fields and getattr(current, key) not in (None, fields[key]):
            return False
    if "date_basis" in fields and current.date_basis not in (
        "auto",
        fields["date_basis"],
    ):
        return False
    for key in ("date_from", "min_bytes", "date_to", "max_bytes"):
        prior = getattr(current, key)
        if key in fields and prior is not None:
            if key in ("date_from", "min_bytes") and fields[key] < prior:
                return False
            if key in ("date_to", "max_bytes") and fields[key] > prior:
                return False
    return True


def edit(
    action, changes, current, *, follow_up=False, within_results=False, destination=None
):
    if (action == "narrow" or follow_up) and not compatible(current, changes):
        return {"status": "clarify", "reason": "incompatible"}
    base = current if follow_up or within_results or action == "narrow" else Criteria()
    if "latest" in changes and "largest" not in changes:
        base = replace(base, largest=None)
    elif "largest" in changes and "latest" not in changes:
        base = replace(base, latest=None)
    for key in ("exclude_year", "exclude_month"):
        if key in changes and getattr(base, key) not in (None, changes[key]):
            return {"status": "clarify", "reason": "incompatible"}
    lower = changes.get("min_bytes", base.min_bytes)
    upper = changes.get("max_bytes", base.max_bytes)
    if lower is not None and upper is not None and lower > upper:
        return {"status": "clarify", "reason": "incompatible"}
    criteria = replace(base, **changes)
    if criteria.date_from and criteria.date_to:
        if criteria.date_from[:4] == criteria.date_to[:4] == str(
            criteria.exclude_year
        ) or (
            criteria.date_from[:7] == criteria.date_to[:7]
            and int(criteria.date_from[5:7]) == criteria.exclude_month
        ):
            return {"status": "clarify", "reason": "incompatible"}
    # The origin of a known image is irrelevant to a size-ranked copy.
    # Destructive operations still require the stricter media review.
    image_copy = action == "copy" and criteria.category == "image" and criteria.largest
    if (
        not image_copy
        and (action in OPERATIONS or action in {"select", "add"})
        and criteria.may_include_images
    ):
        criteria = replace(criteria, review_media=True)
    if action in OPERATIONS:
        return proposed(
            "prepare",
            operation=action,
            criteria=criteria.report(),
            **(destination or {}),
        )
    if within_results:
        return proposed(action, criteria=criteria.report(), within_results=True)
    return proposed(action, criteria=criteria.report())


def combined_request(action, text, destination):
    """Only combine an explicit photo set and screenshots from that same set."""
    if action not in {"move", "copy"}:
        return None
    clauses = re.split(r" (?:and|e|ed) (?:delete|elimina|cancella) ", text)
    if len(clauses) != 2:
        return None
    fields = simple_filters(clauses[0], {})
    if not fields or set(fields) != {"category", "date_from", "date_to"}:
        return None
    year = fields["date_from"][:4]
    if (
        fields["category"] not in {"photo", "image"}
        or fields["date_from"] != year + "-01-01"
        or fields["date_to"] != year + "-12-31"
    ):
        return None
    screenshots = re.sub(
        r"that year's|of (?:that|the same) year|from (?:that|the same) year"
        r"|(?:di|dello) (?:quell'anno|quello stesso anno|stesso anno)",
        year,
        clauses[1],
    )
    if simple_filters(screenshots, {}) != {**fields, "category": "screenshot"}:
        return None
    if fields["category"] == "photo":
        fields["category"] = "photo-or-screenshot"
    return proposed(
        "prepare",
        operation=action,
        criteria=Criteria(**fields, review_media=True).report(),
        delete_category="screenshot",
        **destination,
    )


def resolve(question, current, count, visible_count, same_set, reply=None):
    """Only a matching follow-up can complete a pending local question."""
    text = sentence(question)
    if measured := totals.resolve(
        text, visible_count=visible_count, count=count, same_set=same_set, reply=reply
    ):
        return measured
    if clarifications.TRANSFER.fullmatch(text):
        return clarifications.choose_transfer(text, reply)
    if ambiguous := clarifications.AMBIGUOUS.fullmatch(text):
        target, name = literal(ambiguous[1])
        issue = {}
        fields = simple_filters(target, name, issue=issue)
        if not fields and not issue.get("missing"):
            return None if reply else {"status": "clarify"}
        return clarifications.choose_verb(text, reply)

    action, target = verb(text)
    target, destination = transfer_target(action, target)
    implicit_copy = action == "copy" and destination and not target
    if implicit_copy and (not count or visible_count == 0):
        if reply:
            return None
        if clarifications.italian(text):
            return clarifications.ask(
                "Seleziona i file da copiare oppure indicami quali file vuoi copiare.",
                "Apri file",
            )
        return clarifications.ask(
            "Select files or tell me which files you want to copy.", "Open files"
        )
    if action in OPERATIONS:
        reference = target
        requested = clarifications.named_scope(
            reference, visible_count=visible_count, selection_count=count
        )
        if implicit_copy or requested or clarifications.REFERENCE.fullmatch(reference):
            if reply and requested:
                return None
            if not requested and visible_count == 0:
                # A known empty view must never fall back to hidden marks.
                return None if reply else {"status": "clarify"}
            selected = requested or clarifications.scope(
                text,
                visible_count=visible_count,
                selection_count=count,
                same_set=same_set,
                reply=reply,
            )
            if not isinstance(selected, str):
                return selected
            if selected == "visible":
                if not visible_count:
                    return {"status": "clarify"}
                criteria = (
                    replace(current, review_media=True)
                    if current.may_include_images
                    else current
                )
                return proposed(
                    "prepare",
                    operation=action,
                    scope="visible",
                    **destination,
                    criteria=criteria.report(),
                )
            if not count:
                return {"status": "clarify"}
            if visible_count is None and not implicit_copy:
                return proposed("prepare", operation=action, **destination)
            return proposed("prepare", operation=action, scope="marked", **destination)

    target, name = literal(target)
    if action not in OPERATIONS:
        target = search_scope(target)
    if bounded := clarifications.bounds(target):
        rest, limits, corrected = bounded
        if reply and not corrected:
            return None
        if not 0 <= limits.get("min_bytes", 0) <= limits.get("max_bytes", 0) < 2**53:
            return {"status": "clarify", "reason": "incompatible"}
        issue = {}
        fields = simple_filters(rest, {**name, **limits}, issue=issue)
        if not fields:
            return None if reply else {"status": "clarify", **issue}
        if corrected:
            accepted = clarifications.correction(text, corrected, reply)
            if accepted is not True:
                return dict(accepted, reason="incompatible") if accepted else None
        only = re.search(r"\b(?:only|solo)\b", rest)
        if only and action == "show" and current != Criteria():
            action = "narrow"
        return edit(
            action,
            fields,
            current,
            follow_up=action in {"select", "add"} and bool(only),
            destination=destination,
        )

    if not name and not re.search(
        r"\b(?:name|filename|named|nome|chiamat\w*)\b", target, re.I
    ):
        if subject := clarifications.SUBJECT.fullmatch(target):
            # A complete filter such as "foto di marzo 2024" needs no
            # clarification. Let local() keep its dates, action and destination.
            issue = {}
            if simple_filters(target, {}, issue=issue) or issue:
                return None
            if subject[2].casefold() in MONTH:
                return None
            fields = simple_filters(subject[1] + (subject[3] or ""), {})
            if fields and fields.get("category"):
                alternative = clarifications.content(text, subject[2], reply)
                if alternative is True:
                    return edit("show", {**fields, "name": subject[2]}, current)
                return dict(alternative, reason="unsupported") if alternative else None
    return None


def _local(question, current, count, visible_count, same_set):
    resolved = resolve(question, current, count, visible_count, same_set)
    if resolved:
        return resolved
    text = sentence(question)
    low = text.casefold()
    if low in {
        "undo",
        "undo edit",
        "undo last change",
        "annulla",
        "annulla modifica",
        "annulla ultima modifica",
    }:
        return proposed("undo")
    destination = re.sub(
        r"^(?:show(?: me)?|go to|open|mostra(?:mi)?|vai a|apri) (?:lo |la |i |the )?",
        "",
        low,
    )
    for view, labels in {
        "overview": ("overview", "panoramica"),
        "storage": ("storage", "space", "spazio", "memoria"),
        "files": ("files", "file"),
    }.items():
        if destination in labels:
            return proposed("navigate", view=view)

    goal = space_goal.propose(low, current, count)
    if goal:
        return goal
    if omitted := EXCLUDE.fullmatch(low):
        if (current == Criteria() and not count) or not (
            changes := exclusion(omitted[1])
        ):
            return {"status": "clarify"}
        return edit("narrow", changes, current)

    action, target = verb(text)
    target, destination = transfer_target(action, target)
    combined = combined_request(
        action, target.casefold().replace("’", "'"), destination
    )
    if combined:
        return combined
    # "show" is also the default for unrecognized text. Require an actual
    # imperative before offering a removal review for a compound request.
    list_first = action == "select" or (
        action == "show" and re.match(r"^(?:show(?: me)?|mostra(?:mi)?) ", low)
    )
    if list_first and re.fullmatch(
        r"(?:(?:all|tutti) )?(?:(?:the|gli) )?screenshots? (?:and delete them(?: from (?:my|the) phone)?|e (?:eliminali|cancellali)(?: dal telefono)?)",
        target,
        re.I,
    ):
        action, target = "delete", "screenshots"
    if low in {
        "select them",
        "selezionali",
        "selezionale",
        "selezionameli",
        "selezionamele",
    }:
        if current == Criteria() or visible_count == 0:
            return {"status": "clarify"}
        return edit("select", {}, current, within_results=True)
    if low in {
        "select all",
        "select matches",
        "seleziona tutto",
        "seleziona tutti",
        "seleziona corrispondenze",
    }:
        return edit("select", {}, current, within_results=current != Criteria())
    if low in {
        "add these",
        "add matches",
        "aggiungi questi",
        "aggiungi queste",
        "aggiungi i risultati",
    }:
        if current == Criteria():
            return {"status": "clarify"}
        return edit("add", {}, current, within_results=True)
    target, name = literal(target)
    if action not in OPERATIONS:
        target = search_scope(target)
    filters = dict(name)
    within = WITHIN_RESULTS.search(target)
    if within:
        if current == Criteria() or action in OPERATIONS or action == "total":
            return {"status": "clarify"}
        target = (target[: within.start()] + " " + target[within.end() :]).strip(" ,")
        if action == "show":
            action, target = verb(target)
            if action in OPERATIONS or action == "total":
                return {"status": "clarify"}
    only = re.search(r"\b(?:only|solo)\b", target, re.I)
    if action == "show" and (within or (only and current != Criteria())):
        action = "narrow"
    issue = {}
    fields = simple_filters(target, filters, issue=issue)
    if issue:
        return {"status": "clarify", **issue}
    if fields and fields.keys() <= {
        "latest",
        "largest",
        "exclude_month",
        "exclude_year",
    }:
        if not re.search(r"\bfiles?\b", target, re.I):
            if current == Criteria() or action not in {"show", "narrow"}:
                return {"status": "clarify"}
            action = "narrow"
    if fields or (within and not target):
        return edit(
            action,
            fields,
            current,
            follow_up=action in {"select", "add"} and bool(only),
            within_results=bool(within),
            destination=destination,
        )
    if (
        within
        or action in {"add", "total"}
        or re.search(
            r"\b(?:non|no|not|never|senza|without|except|tranne|oppure|don['’]?t)\b",
            low,
        )
    ):
        return {"status": "clarify"}
    # Do not let an uncertain unit or date turn into a looser search.
    if len(list(formats.BOUND.finditer(low))) > 1:
        return {"status": "clarify", "reason": "incompatible"}
    if formats.uncertain_size(low) or re.search(
        r"\b(?:[0-9]{1,4}[-/][0-9]{1,2}[-/][0-9]{1,4}|(?:19|20)[0-9]{2} (?:and|e) (?:19|20)[0-9]{2})\b",
        low,
    ):
        return {"status": "clarify"}
    if action in {"copy", "move"}:
        # Keep a missing count or date local even for an unfamiliar ranking.
        meaning.inspect(target, issue)
        if issue:
            return {"status": "clarify", **issue}
    if name or re.search(r'\b(?:name|filename|named|nome|chiamat\w*)\b|["“«]', low):
        return {"status": "clarify"}
    if re.search(
        r"\b(showing|depicting|featuring|pictured|containing|recognize|recognise|content|"
        r"raffiguran\w*|mostrano|si vede|ritraggono|contenuto|mare|sea)\b"
        r"|\b(?:videos?|photos?|images?|pictures?|foto|immagini) (?:with|of|con|che contengono) (?!\d)",
        low,
    ):
        return {"status": "content", "reason": "unsupported"}
    if re.search(r"\b(received|sent|ricevut\w*|inviat\w*)\b", low):
        return {"status": "message", "reason": "unsupported"}
    if (
        "extensions" in filters
        or action in OPERATIONS
        or re.search(
            r"\b(delete|elimina|cancella|move|sposta|copy|copia|confirm|conferma|or|oppure|o)\b",
            low,
        )
    ):
        return {"status": "clarify", "reason": "unfamiliar"}
    # Storage words can describe a file rank. Do not send an unresolved
    # search down the global capacity explanation path.
    if not FILE_TOPIC.search(low):
        if re.search(
            r"\b(storage|space|spazio|memoria|capacity|capacità|free|liber[oi]|explain|spiega\w*)\b",
            low,
        ):
            return proposed("explain")
        return {"status": "clarify"}
    if DESTINATION.search(text) or re.search(
        r"\b(?:upload|share|install|run|execute|unlock|format|approve|"
        r"carica|condividi|installa|esegui|sblocca|formatta|approva|"
        r"selected|marked|visible|these|those|results|selezionat[ie]|visibili|risultati)\b",
        low,
    ):
        return {"status": "clarify", "reason": "unsupported"}
    # Even an unfamiliar order can lack a required limit. Do not spend a
    # provider call on a value only the owner can supply.
    meaning.inspect(target, issue)
    if issue:
        return {"status": "clarify", **issue}
    return None  # The configured provider may translate more complex metadata filters.


YEAR = re.compile(r"(?:19|20)[0-9]{2}")
CORRECT = re.compile(
    r"(?:no|anzi|invece|correggi|volevo dire|intendevo|actually|instead|i meant)"
    r"[,:]? (?:(?:il|le|i|del|di|nel|the|in) )?(.+)"
)


def correction(value, current):
    """Replace one known filter. A correction cannot initiate an operation."""
    if value in MONTH or YEAR.fullmatch(value):
        # Only rewrite an entire year or month, never guess about custom bounds.
        first, last = current.date_from, current.date_to
        if not first or not last or first[:4] != last[:4]:
            return None
        period = first[:4]
        if first[:7] == last[:7]:
            month = MONTHS[0].split()[int(first[5:7]) - 1]
            period = f"{month} {period}"
        dates = simple_filters(period, {})
        if dates != {"date_from": first, "date_to": last}:
            return None
        if value in MONTH:
            period = f"{value} {first[:4]}"
        else:
            period = period[:-4] + value
        return simple_filters(period, {})
    if LIMIT.fullmatch(value) and current.limit:
        key = "largest" if current.largest else "latest"
        return {key: int(value) if value.isdigit() else COUNTS[value]}
    fields = simple_filters(value, {})
    if fields and len(fields) == 1:
        key = next(iter(fields))
        if key in {"category", "source", "exclude_year", "exclude_month"} and getattr(
            current, key
        ):
            return fields
    return None


def pending_field(text, value):
    """Correct a unique filter token, never a name, destination or exclusion."""
    if value in MONTH:
        pattern = "|".join(MONTH)
    elif LIMIT.fullmatch(value) and not YEAR.fullmatch(value):
        pattern = rf"(?!(?:19|20)[0-9]{{2}}\b){COUNT}"
    else:
        words = [word for names in CATEGORIES_BY_WORD.values() for word in names]
        if value not in words:
            return None
        pattern = "|".join(words)
    action, body = verb(text)
    subject, _ = transfer_target(action, body)
    subject, name = literal(subject)
    if name or QUOTED.search(text) or not subject:
        return None
    # A size value is not a rank. Preserve the offsets of all masked spans.
    masked = subject.lower()
    if len(masked) != len(subject) or text.count(subject) != 1:
        return None
    for protected in (EXCLUDE, formats.BOUND, clarifications.SIZE_RANGE):
        masked = protected.sub(lambda match: " " * len(match[0]), masked)
    matches = list(re.finditer(rf"(?<!\S)(?:{pattern})(?!\S)", masked))
    if len(matches) != 1:
        return None
    start, end = matches[0].span()
    return text.replace(subject, subject[:start] + value + subject[end:])


def complete(text, missing, reply):
    """Keep the original request local. Reparse it after each accepted answer."""
    value = clarifications.clean(reply)
    if fixed := CORRECT.fullmatch(value):
        value = fixed[1]
    if transfer := clarifications.TRANSFER.fullmatch(text):
        if choice := clarifications.choose_transfer(text, value):
            return f"{choice} {transfer[1]}"
    if ambiguous := clarifications.AMBIGUOUS.fullmatch(text):
        if choice := clarifications.choose_verb(text, value):
            word = (
                {"copy": "Copia", "show": "Mostra", "select": "Seleziona"}[choice]
                if clarifications.italian(text)
                else choice
            )
            return f"{word} {ambiguous[1]}"
    if fixed and (choice := clarifications.choose_transfer(text, value)):
        action, body = verb(text)
        if action in {"copy", "move"}:
            return f"{choice} {body}"
    if fixed and missing in {"year", "limit"}:
        if changed := pending_field(text, value):
            return changed
    if missing == "year":
        value = re.sub(r"^(?:del|nel|in|anno|year) ", "", value)
        if not YEAR.fullmatch(value):
            return None
    elif missing == "limit":
        if not LIMIT.fullmatch(value) or YEAR.fullmatch(value):
            return None
    else:
        return None
    # Insert before the noun phrase so a trailing name, exclusion or target
    # cannot swallow the answer. Preserve a leading destination as well.
    _, body = verb(text)
    position = text.rfind(body)
    if prefix := FRONT_TARGET.match(body):
        position += prefix.end()
    return f"{text[:position]}{value} {text[position:]}"


def one_typo(word, target):
    """One insertion, deletion, substitution or adjacent transposition."""
    if abs(len(word) - len(target)) > 1 or word == target:
        return False
    if len(word) < len(target):
        word, target = target, word
    for i, char in enumerate(target):
        if word[i] == char:
            continue
        if len(word) != len(target):
            return word[i + 1 :] == target[i:]
        return word[i + 1 :] == target[i + 1 :] or (
            word[i : i + 2] == target[i : i + 2][::-1]
            and word[i + 2 :] == target[i + 2 :]
        )
    return True  # Extra final character.


def ranking_typo(question, state):
    """Suggest a complete, locally verified request, never a partial filter."""
    action, body = verb(sentence(question))
    if action not in {"show", "select", "copy", "move"} or WITHIN_RESULTS.search(body):
        return None
    body, destination = transfer_target(action, body)
    evidence = meaning.inspect(body)
    if not evidence:
        return None
    fields, unknown = evidence
    if not fields.get("category") or fields.keys() & {"name", "largest", "latest"}:
        return None
    counts = [word for word in unknown if LIMIT.fullmatch(word)]
    if len(counts) != 1:
        return None
    number = counts[0]
    unknown.remove(number)
    it = clarifications.italian(question)
    if it and len(unknown) == 2 and unknown[0] in {"più", "piu"}:
        words = ("grandi", "pesanti", "recenti")
    elif len(unknown) == 1:
        feminine = re.search(r"\ble\b", body, re.I) or fields["category"] in {
            "photo",
            "image",
        }
        words = (
            ("ultime" if feminine else "ultimi", "recenti")
            if it
            else ("latest", "newest", "recent", "largest", "biggest")
        )
    else:
        return None
    word = unknown[-1]
    matches = [target for target in words if one_typo(word, target)]
    if len(matches) != 1 or not word.isascii() or not word.isalpha():
        return None
    corrected, edits = re.subn(
        rf"(?<!\S){word}(?=\s|[?!.]*$)", matches[0], question, flags=re.I
    )
    if edits != 1 or len(corrected) > 1600:
        return None
    # Reparse without guessing. The only new constraint must be the ranking.
    key = (
        "largest"
        if matches[0] in {"largest", "biggest", "grandi", "pesanti"}
        else "latest"
    )
    limit = int(number) if number.isdigit() else COUNTS[number]
    expected = edit(action, {**fields, key: limit}, state[0], destination=destination)
    if expected["status"] != "proposed" or _local(corrected, *state) != expected:
        return None
    return {
        "status": "clarify",
        "reason": "typo",
        "answer": f"Intendevi «{corrected}»?" if it else f"Did you mean “{corrected}”?",
        "choices": [
            {"label": "Sì, procedi" if it else "Yes, continue", "reply": corrected}
        ],
    }


def local(
    question, current, count, visible_count=None, same_set=False, previous_question=None
):
    state = current, count, visible_count, same_set
    if previous_question:
        prior = _local(previous_question, *state)
        if prior and (prior.get("choices") or prior.get("missing")):
            text = sentence(previous_question)
            if updated := complete(text, prior.get("missing"), question):
                if len(updated) > 1600:
                    return {"status": "clarify", "reason": "unverified_meaning"}
                result = local(updated, *state)
                if result is None and prior.get("missing") in {"year", "limit"}:
                    action, body = verb(updated.casefold())
                    if action == "show" and not re.search(r"\b(?:only|solo)\b", body):
                        if fields := meaning.filters(body):
                            result = edit(action, fields, current)
                if result and result.get("status") in {
                    "clarify",
                    "proposed",
                    "content",
                }:
                    return dict(
                        result,
                        previous_question=updated,
                        response_language="it"
                        if clarifications.italian(previous_question)
                        else "en",
                    )
                return {"status": "clarify", "reason": "unverified_meaning"}
            if not prior.get("missing"):
                resolved = resolve(previous_question, *state, question)
                if isinstance(resolved, dict):
                    return dict(
                        resolved,
                        previous_question=previous_question,
                        response_language="it"
                        if clarifications.italian(previous_question)
                        else "en",
                    )
            if prior.get("missing") and (
                re.fullmatch(r"[0-9]+", question.strip())
                or CORRECT.fullmatch(clarifications.clean(question))
            ):
                return local(previous_question, *state)
    if fixed := CORRECT.fullmatch(clarifications.clean(question)):
        if changes := correction(fixed[1], current):
            return edit("show", {**current.report(), **changes}, current)
        return {"status": "clarify", "reason": "unverified_meaning"}
    result = _local(question, *state)
    if result in (
        None,
        {"status": "clarify"},
        {"status": "clarify", "reason": "unfamiliar"},
    ):
        result = ranking_typo(question, state) or result
    if result == {"status": "clarify"}:
        # A recognized range or exclusion can make the strict shortcut
        # decline unfamiliar wording. Keep it eligible only if all of those
        # constraints are independently checkable and no reference is lost.
        action, body = verb(sentence(question).casefold())
        if (
            action in {"show", "select", "narrow"}
            and FILE_TOPIC.search(body)
            and not WITHIN_RESULTS.search(body)
            and (EXCLUDE.search(body) or clarifications.bounds(body))
            and meaning.filters(body)
        ):
            return None
    if not result or result["status"] not in {"clarify", "content"}:
        return result
    if result.get("missing") in {"year", "limit"}:
        result = clarifications.missing_value(question, result["missing"])
    if result.get("choices"):
        result.setdefault("reason", "ambiguous")
        result["previous_question"] = question
        result["response_language"] = "it" if clarifications.italian(question) else "en"
    elif result.get("reason") == "incompatible":
        result["answer"] = (
            "I criteri sono incompatibili. Correggi i limiti o seleziona i file manualmente."
            if clarifications.italian(question)
            else "The filters conflict. Correct the bounds or select the files manually."
        )
    return result
