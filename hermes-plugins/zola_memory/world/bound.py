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
_CLOSED = frozenset({
    "parent_of", "partner_of", "owns", "uses", "leases", "running_state", "in_shop",
})
_BOTH = frozenset({"parent_of", "partner_of", "owns", "uses", "leases"})


def words(text: str) -> list:
    """His words, compared after quotes, dashes, case, and spacing."""
    folded = str(text or "").casefold().translate({
        0x2019: "'",
        0x2018: "'",
        0x02BC: "'",
        0x2032: "'",
        0x2013: "-",
        0x2014: "-",
        0x2015: "-",
        0x2212: "-",
    })
    cleaned = []
    for char in folded:
        cleaned.append(char if char.isalnum() or char in "'-" else " ")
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


_NOUNS = frozenset({
    "password", "passcode", "passphrase", "pin", "code", "combination",
    "combo", "lockbox", "social", "login", "ssn", "username", "keypad",
})
_NOT_THIS_CODE = frozenset({"zip", "area", "part", "paint", "promo"})
_KEY_WORDS = frozenset({"wifi", "wi-fi", "wireless", "network", "wpa"})
_DIGIT_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_ASSIGNING = frozenset({"is", "was", "are", "still", "to", "set"})


def _stem(token: str) -> str:
    if token.endswith("'s"):
        return token[:-2]
    return token


def _trouble_code(token: str) -> bool:
    return re.fullmatch(r"[a-z]\d{3,4}", token) is not None


def _value_token(token: str) -> bool:
    if _trouble_code(token):
        return False
    if re.fullmatch(r"\d{3,}", token):
        return True
    if re.fullmatch(r"\d{1,4}(?:-\d{1,4})+", token):
        digits = re.sub(r"\D", "", token)
        return len(digits) >= 3
    if len(token) >= 6 and any(char.isalpha() for char in token) and any(char.isdigit() for char in token):
        return True
    return False


def _value_after(stems: list, index: int) -> bool:
    """A value given for the noun: digits, a dashed number, or a mixed token."""
    group = ""
    for token in stems[index + 1:]:
        digit = _DIGIT_WORDS.get(token, "")
        if digit or (token.isdigit() and len(token) <= 4):
            group += digit or token
            if len(group) >= 3:
                return True
            continue
        group = ""
        if _value_token(token):
            return True
        if token.isalpha() and len(token) >= 8:
            return True
    return False


def _redactor_hits(text: str) -> bool:
    try:
        from . import cross_plugin
    except ImportError:
        from world import cross_plugin
    ranker = cross_plugin.resolve_workspace("ranker", "_redact")
    if ranker is None:
        return False
    try:
        redacted = ranker._redact(text)
    except Exception:
        return False
    return str(redacted or "") != str(text or "")


def _secret(text: str) -> bool:
    """A credential noun and a value being given for it. No value: keep it."""
    if _redactor_hits(text):
        return True
    stems = [_stem(token) for token in words(text)]
    folded = set(stems)
    if "secret" in folded:
        index = stems.index("secret")
        after = stems[index + 1: index + 2]
        if after and after[0] in {"code", "pin", "password", "number"} and _value_after(stems, index):
            return True
    for index, token in enumerate(stems):
        previous = stems[index - 1] if index else ""
        if token == "license":
            nxt = stems[index + 1] if index + 1 < len(stems) else ""
            if previous != "driver" and nxt != "number":
                continue
        elif token == "key":
            if previous not in _KEY_WORDS:
                continue
        elif token not in _NOUNS:
            continue
        if token == "pin" and index + 1 < len(stems) and stems[index + 1] == "number":
            after = stems[index + 2] if index + 2 < len(stems) else ""
            if after not in _ASSIGNING and after not in _DIGIT_WORDS and not _value_token(after):
                continue
        if token == "code" and previous in _NOT_THIS_CODE:
            continue
        if token == "pin" and index + 1 < len(stems) and stems[index + 1] in {"pad", "collection"}:
            continue
        if _value_after(stems, index):
            return True
    if "card" in folded and "number" in folded and any(_value_token(token) for token in stems):
        return True
    if "account" in folded and any(_value_token(token) for token in stems):
        return True
    if "id" in folded and "number" in folded and any(_value_token(token) for token in stems):
        return True
    return False


def _request(text: str) -> bool:
    """She decides what is worth keeping. The first word is not a request."""
    return False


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
