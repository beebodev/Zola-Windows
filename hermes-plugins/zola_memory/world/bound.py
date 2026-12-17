"""She proposes the parts. Code checks them against his words.

A sentence that does not fit is a plain note. A request to her is not kept.
A secret is a PIN, code, password, card, account or ID number, judged in context.
"""

from __future__ import annotations

_FAMILY = frozenset({
    "son", "daughter", "child", "father", "mother", "dad", "mom", "mum",
    "parent", "wife", "husband", "partner", "spouse", "brother", "sister",
})
_OWNS = frozenset({"own", "owns", "owned", "mine"})
_USES = frozenset({
    "drive", "drives", "driving", "drove", "use", "uses", "using", "ride", "rides",
})
_PRONOUNS = frozenset({"he", "she", "it", "his", "her", "they", "them", "i", "me", "we"})
_ROLES = _FAMILY | _PRONOUNS
_DET = frozenset({"a", "an", "the", "my", "his", "her", "our", "their", "this", "that"})
_TRAIL = frozenset({"now", "today", "still", "again", "too", "please"})
_NEG = frozenset({
    "not", "no", "never", "dont", "don't", "doesnt", "doesn't", "didnt", "didn't",
    "isnt", "isn't", "arent", "aren't", "wasnt", "wasn't", "werent", "weren't",
    "cant", "can't", "cannot", "wont", "won't", "nothing",
})
_MAYBE = frozenset({"might", "maybe", "perhaps", "may"})
_REPORTED = frozenset({"said", "says", "told", "telling"})
_ASK = frozenset({
    "do", "does", "did", "is", "are", "was", "were", "what", "who", "whom",
    "whose", "how", "when", "where", "why", "which", "can", "could", "would", "should",
})
_CONFIRM = frozenset({"yes", "thats", "that's", "right", "correct", "ok", "okay"})
_CONTRACTION = frozenset({
    "that", "it", "he", "she", "let", "there", "here", "what", "who", "where",
})
_REQUEST = frozenset({"forget", "call", "text", "email", "remind"})
_CREDENTIAL = frozenset({"password", "passcode", "passphrase"})
_NUMBER_CONTEXT = frozenset({
    "mile", "miles", "mileage", "price", "priced", "dollar", "dollars", "cost",
    "year", "years", "part",
})


def words(text: str) -> list:
    cleaned = []
    for char in str(text or "").casefold():
        cleaned.append(char if char.isalnum() or char == "'" else " ")
    return [word for word in "".join(cleaned).split() if word]


def _tokens(text: str) -> list:
    """(stem, possessive). wife's and Tobin's keep the stem."""
    found = []
    for word in words(text):
        if word.endswith("'s") and len(word) > 2 and word[:-2] not in _CONTRACTION:
            found.append((word[:-2], True))
        else:
            found.append((word, False))
    return found


def _stems(tokens) -> list:
    return [stem for stem, _poss in tokens]


def _head(side) -> str:
    skip = _DET | _TRAIL | {"is", "are", "was", "were", "be", "been", "am"}
    stems = [stem for stem, _poss in side if stem not in skip]
    return stems[-1] if stems else ""


def _named(proposed: str, token: str, resolved: bool) -> bool:
    if not proposed:
        return token in {"i", "me", "mine"}
    name = (words(proposed) or [""])[-1]
    if name == token:
        return True
    return bool(resolved and token in _ROLES)


def _in_clause(proposed: str, tokens, resolved: bool) -> bool:
    if not proposed:
        return False
    name = (words(proposed) or [""])[-1]
    if any(stem == name for stem, _poss in tokens):
        return True
    return bool(resolved and any(stem in _ROLES for stem, _poss in tokens))


def _secret(text: str) -> bool:
    stems = _stems(_tokens(text))
    folded = set(stems)
    if folded & _NUMBER_CONTEXT and not (folded & _CREDENTIAL):
        if "code" not in folded and "pin" not in folded:
            return False
    if folded & _CREDENTIAL:
        return True
    if "pin" in folded:
        previous = stems[stems.index("pin") - 1] if stems.index("pin") else ""
        if previous in {"my", "his", "her", "our"}:
            return True
        if any(stem.isdigit() and len(stem) >= 4 for stem in stems):
            return True
    if "code" in folded and folded & {"safe", "access", "door", "gate", "alarm"}:
        return True
    if "secret" in folded:
        idx = stems.index("secret")
        after = stems[idx + 1:idx + 2]
        if after and after[0] in {"code", "pin", "password", "number"}:
            return True
    if "card" in folded and "number" in folded:
        return True
    if "account" in folded and ("number" in folded or any(stem.isdigit() and len(stem) >= 4 for stem in stems)):
        return True
    if "id" in folded and "number" in folded:
        return True
    return False


def _question(text: str, stems: list) -> bool:
    if not stems:
        return False
    if stems[0] in _ASK:
        return True
    raw = str(text or "")
    if "?" in raw and "," not in raw:
        return True
    return False


def _split_both(tokens, predicate: str):
    stems = _stems(tokens)
    if "both" not in stems or "and" not in stems:
        return None
    verbs = _USES if predicate in ("", "uses") else _OWNS if predicate == "owns" else _USES | _OWNS
    split = None
    for index, stem in enumerate(stems):
        if stem in verbs:
            split = index
            break
    if split is None:
        return None
    left = [stem for stem in stems[:split] if stem not in _DET | {"and", "both"}]
    right = [stem for stem in stems[split + 1:] if stem not in _DET | {"both"}]
    names = [stem for stem in left if stem not in verbs]
    if len(names) < 2 or not right:
        return None
    what = right[-1]
    relation = "uses" if stems[split] in _USES else "owns"
    if predicate and predicate not in (relation, ""):
        return None
    return [
        {"who": name, "what": what, "predicate": relation}
        for name in names[:2]
    ]


def decide(proposal: dict | None, his_words: str = "") -> dict:
    """claim, note, question, or refusal. A miss is a note of his words."""
    proposal = proposal or {}
    text = str(proposal.get("his_words") or his_words or proposal.get("said") or proposal.get("text") or "")
    tokens = _tokens(text)
    stems = _stems(tokens)
    folded = set(stems)
    if _secret(text):
        return {"label": "refusal", "reason": "secret"}
    if stems and stems[0] in _REQUEST and "that" not in stems[:4]:
        return {"label": "refusal", "reason": "request"}
    if folded and folded <= _CONFIRM:
        prior = proposal.get("prior")
        if not isinstance(prior, dict):
            return {"label": "question", "reason": "needs_prior"}
        return decide(prior, str(prior.get("his_words") or prior.get("said") or ""))
    who = str(proposal.get("who") or proposal.get("subject") or "").strip()
    resolved = bool(proposal.get("resolved"))
    if who and (words(who) or [""])[-1] in _PRONOUNS - {"i", "me", "mine"} and not resolved:
        return {"label": "question", "reason": "unresolved"}
    if proposal.get("ask") is True or _question(text, stems):
        return {"label": "question", "reason": "question"}
    if folded & _NEG or folded & _MAYBE or folded & _REPORTED:
        return {"label": "note", "reason": "plain"}
    predicate = str(proposal.get("predicate") or "")
    what = str(proposal.get("what") or "").strip()
    parts = _split_both(tokens, predicate)
    if "both" in folded:
        if parts:
            return {"label": "claim", "reason": parts[0]["predicate"], "parts": parts}
        if predicate:
            return {"label": "question", "reason": "which_one"}
        return {"label": "note", "reason": "plain"}
    if predicate in ("running_state", "in_shop"):
        if not _in_clause(what, tokens, resolved):
            return {"label": "note", "reason": "plain"}
        if predicate == "in_shop":
            joined = " ".join(stems)
            if "in the shop" not in joined and "in a shop" not in joined:
                return {"label": "note", "reason": "plain"}
        elif len([stem for stem in stems if stem not in _DET]) < 2:
            return {"label": "note", "reason": "plain"}
        return {"label": "claim", "reason": predicate, "value": text}
    if predicate == "parent_of" or (predicate == "partner_of"):
        if not _family_join(tokens, who, resolved, predicate):
            return {"label": "note", "reason": "plain"}
        return {"label": "claim", "reason": predicate}
    if predicate == "owns" and _owns_join(tokens, who, what, resolved):
        return {"label": "claim", "reason": "owns"}
    if predicate == "uses" and _verb_join(tokens, _USES, who, what, resolved):
        return {"label": "claim", "reason": "uses"}
    if predicate in ("leases",) and _verb_join(tokens, frozenset({"lease", "leases", "leased"}), who, what, resolved):
        return {"label": "claim", "reason": predicate}
    return {"label": "note", "reason": "plain"}


def _family_join(tokens, who: str, resolved: bool, predicate: str) -> bool:
    stems = _stems(tokens)
    family = [stem for stem, poss in tokens if stem in _FAMILY]
    if predicate == "partner_of":
        family = [stem for stem in family if stem in {"wife", "husband", "partner", "spouse"}]
    elif predicate == "parent_of":
        family = [stem for stem in family if stem in {"son", "daughter", "child", "father", "mother", "dad", "mom", "mum", "parent"}]
    if not family or not _in_clause(who, tokens, resolved):
        return False
    # A family word that only modifies some other head ("son's boss drives") does not join who.
    for index, stem in enumerate(stems):
        if stem not in _USES and stem not in _OWNS and stem != "got":
            continue
        head = _head(tokens[:index])
        if head and head not in family and head not in _ROLES:
            return False
    return True


def _verb_join(tokens, verbs, who: str, what: str, resolved: bool) -> bool:
    for index, (stem, poss) in enumerate(tokens):
        if poss or stem not in verbs:
            continue
        subject = _head(tokens[:index])
        obj = _head(tokens[index + 1:])
        if _named(who, subject, resolved) and (not what or _named(what, obj, False) or _in_clause(what, tokens[index + 1:], False)):
            if what and not _named(what, obj, False) and not _in_clause(what, tokens[index + 1:], False):
                return False
            return True
    return False


def _owns_join(tokens, who: str, what: str, resolved: bool) -> bool:
    if _verb_join(tokens, _OWNS, who, what, resolved):
        return True
    stems = _stems(tokens)
    if "got" in stems:
        index = stems.index("got")
        owner = _head(tokens[:index])
        obj = _head(tokens[index + 1:])
        if _named(who, owner, resolved) and (not what or _named(what, obj, False)):
            return True
    if "mine" in stems:
        index = stems.index("mine")
        thing = _head(tokens[:index])
        speaker = who.casefold() in {"", "i", "me", "mine", "brian"} or _named(who, "mine", resolved)
        if speaker and (not what or _named(what, thing, False)):
            return True
    return False


def classify(sentence: str) -> str:
    """A bare sentence, with no proposed parts. A secret or a request is refused."""
    return decide({"text": sentence}, sentence)["label"]
