"""She proposes the parts. Code checks his words, the parties, and secrets.

The meaning check can only lower a fact. It does not choose the parties,
and it does not overrule a refusal.
"""

from __future__ import annotations

import re

try:
    from . import meaning
except ImportError:
    from world import meaning

_PRONOUNS = frozenset({
    "he", "she", "it", "they", "him", "her", "them", "his", "their",
})
_SELF = frozenset({"i", "me", "mine", "my"})
_SKIP_NAME = frozenset({
    "The", "A", "An", "My", "His", "Her", "Our", "Their", "I", "He", "She",
    "It", "They", "We", "Yes", "That", "This", "And", "But",
})
_REQUEST = frozenset({"forget", "call", "text", "email", "remind"})
_STATEMENT = frozenset({"is", "are", "was", "were"})
_CREDENTIAL = frozenset({"password", "passcode", "passphrase"})
_CODE_PLACE = frozenset({"safe", "access", "door", "gate", "alarm", "garage"})
_NUMBER_CONTEXT = frozenset({
    "mile", "miles", "mileage", "price", "priced", "dollar", "dollars", "cost",
    "year", "years", "part",
})
_CLOSED = frozenset({
    "parent_of", "partner_of", "owns", "uses", "leases", "running_state", "in_shop",
})
_BOTH = frozenset({"parent_of", "partner_of", "owns", "uses", "leases"})


def words(text: str) -> list:
    cleaned = []
    for char in str(text or "").casefold():
        cleaned.append(char if char.isalnum() or char == "'" else " ")
    return [word for word in "".join(cleaned).split() if word]


def _proper(text: str) -> list:
    found = []
    for raw in re.findall(r"[A-Za-z0-9']+", str(text or "")):
        if raw[:1].isupper() and raw not in _SKIP_NAME and not raw.isupper():
            found.append(raw)
        elif any(ch.isdigit() for ch in raw) and any(ch.isalpha() for ch in raw):
            if raw not in found:
                found.append(raw)
    return found


def _mentioned(name: str, text: str) -> bool:
    if not name:
        return False
    folded = name.casefold()
    return folded in words(text) or folded in str(text or "").casefold()


def resolve_party(proposed: str, said: str, previous: str, other: str = "") -> str:
    """A name in the clause, or one party this message and the previous one name."""
    token = " ".join(str(proposed or "").split())
    folded = token.casefold()
    blob_words = set(words(said)) | set(words(previous))
    if folded in _SELF or folded == "brian":
        if folded == "brian" or blob_words & _SELF or "brian" in blob_words:
            return "Brian"
        return ""
    if folded in _PRONOUNS:
        names = []
        for name in _proper(said) + _proper(previous):
            if other and name.casefold() == other.casefold():
                continue
            if name not in names:
                names.append(name)
        if len(names) == 1:
            return names[0]
        return ""
    if _mentioned(token, said) or _mentioned(token, previous):
        return token
    return ""


def render_fact(predicate: str, subject: str, obj: str, said: str = "") -> str:
    """One plain sentence. The subject and the object stay in that order."""
    subject = subject or "someone"
    obj = obj or "something"
    if predicate == "parent_of":
        return "%s is %s's parent." % (subject, obj)
    if predicate == "partner_of":
        return "%s is %s's partner." % (subject, obj)
    if predicate == "owns":
        return "%s owns %s." % (subject, obj)
    if predicate == "uses":
        return "%s uses %s." % (subject, obj)
    if predicate == "leases":
        return "%s leases %s." % (subject, obj)
    if predicate == "running_state":
        return "The condition of %s is: %s" % (obj, str(said or "").strip())
    if predicate == "in_shop":
        return "%s is in the shop." % obj
    return ""


def _secret(text: str) -> bool:
    """A clear credential. A count, a part number, or the word pin alone is not one."""
    stems = words(text)
    folded = set(stems)
    if folded & _CREDENTIAL:
        return True
    if "pin" in folded:
        index = stems.index("pin")
        previous = stems[index - 1] if index else ""
        nxt = stems[index + 1] if index + 1 < len(stems) else ""
        if previous in {"my", "his", "her", "our"} or nxt == "number" or nxt.isdigit():
            return True
    if "code" in folded:
        index = stems.index("code")
        window = set(stems[max(0, index - 2): index + 3])
        if window & _CODE_PLACE:
            return True
        if any(stem.isdigit() and len(stem) >= 3 for stem in stems):
            if "part" in folded or folded & _NUMBER_CONTEXT:
                return False
            return True
    if "secret" in folded:
        index = stems.index("secret")
        after = stems[index + 1: index + 2]
        if after and after[0] in {"code", "pin", "password", "number"}:
            return True
    if "card" in folded and "number" in folded:
        return True
    if "account" in folded and (
        "number" in folded or any(stem.isdigit() and len(stem) >= 4 for stem in stems)
    ):
        return True
    if "id" in folded and "number" in folded:
        return True
    return False


def _request(text: str) -> bool:
    stems = words(text)
    if not stems or stems[0] not in _REQUEST:
        return False
    if len(stems) > 1 and stems[1] in _STATEMENT:
        return False
    return True


def parties_in_words(who: str, what: str, said: str, previous: str = "") -> bool:
    """Who and what are in his words, or code can point a pronoun at one party."""
    if who and not resolve_party(who, said, previous, what):
        return False
    if what and not resolve_party(what, said, previous, who):
        return False
    return True


def decide(proposal: dict | None, his_words: str = "", previous: str = "", untrusted: bool = False) -> dict:
    """claim, note, question, or refusal. The checker never raises a refusal."""
    proposal = proposal or {}
    text = str(his_words or proposal.get("said") or "")
    if _secret(text):
        return {"label": "refusal", "reason": "secret", "parts": []}
    if _request(text):
        return {"label": "refusal", "reason": "request", "parts": []}
    if "?" in text:
        return {"label": "question", "reason": "question", "parts": []}
    predicate = str(proposal.get("predicate") or "")
    if predicate not in _CLOSED:
        return {"label": "note", "reason": "not_a_claim", "parts": []}
    who = str(proposal.get("who") or proposal.get("subject") or "")
    what = str(proposal.get("what") or "")
    subject = resolve_party(who, text, previous, what) if who else ""
    obj = resolve_party(what, text, previous, who) if what else ""
    needs_who = predicate in _BOTH
    if (needs_who and not subject) or not obj:
        return {"label": "note", "reason": "not_in_words", "parts": []}
    fact = render_fact(predicate, subject, obj, text)
    answer = meaning.agrees(text, fact, previous if _needs_previous(text) else "", untrusted=untrusted)
    if answer != "yes" or untrusted:
        return {"label": "note", "reason": "not_confirmed" if answer != "yes" else "sender_report", "parts": [], "fact": fact}
    return {
        "label": "claim",
        "reason": "yes",
        "fact": fact,
        "parts": [{"who": subject, "what": obj, "predicate": predicate}],
    }


def _needs_previous(text: str) -> bool:
    return bool(set(words(text)) & (_PRONOUNS | {"yes", "thats", "that's", "right"}))
