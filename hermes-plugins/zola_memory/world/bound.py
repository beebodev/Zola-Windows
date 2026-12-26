"""She proposes the parts. Code checks his words, the parties, and secrets.

The meaning check can only lower a fact. It does not choose the parties,
and it does not overrule a refusal.
"""

from __future__ import annotations

import re
from pathlib import Path

try:
    from .. import vocabulary
    from . import meaning
except ImportError:
    import vocabulary
    from world import meaning

SELF = vocabulary.ANCHOR_PRINCIPAL_ID

_PRONOUNS = frozenset({
    "he", "she", "it", "they", "him", "her", "them", "his", "their",
})
_SELF = frozenset({
    "i", "me", "mine", "my", "i'm", "i've", "i'd", "i'll", "im",
})
_SKIP_NAME = frozenset({
    "The", "A", "An", "My", "His", "Her", "Our", "Their", "I", "He", "She",
    "It", "They", "We", "Yes", "That", "This", "And", "But", "Dad", "Mom",
    "Mum", "Father", "Mother",
})
_ORG = frozenset({
    "company", "the company", "firm", "the firm", "organisation",
    "organization", "corp", "inc",
})
_ROLE = frozenset({
    "wife", "husband", "son", "daughter", "mom", "mum", "mother", "dad",
    "father", "brother", "sister", "nephew", "niece", "girlfriend",
    "boyfriend", "friend", "boss", "partner", "child", "kids",
    "father-in-law", "mother-in-law", "in-law",
})
_GENERIC_VEHICLE = frozenset({
    "car", "truck", "van", "vehicle", "auto", "automobile",
    "hatchback", "wagon", "pickup", "suv", "jeep",
})
_VEHICLE_MOD = frozenset({
    "old", "used", "new", "blue", "green", "red", "black", "white",
    "silver", "grey", "gray", "company",
})
_VEHICLE_AFTER = re.compile(
    r"\b(?:owns|owned|drives|drive|uses|used|sold|sells|renting|rents|"
    r"leases|lease|bought|buy)\s+"
    r"((?:(?:a|an|the|his|her|my)\s+)?"
    r"(?:[A-Za-z]+'s\s+)?"
    r"(?:(?:old|used|new|blue|green|red|black|white|silver|grey|gray|company)\s+)?"
    r"[A-Za-z0-9][A-Za-z0-9'-]*)",
    re.I,
)
_VEHICLE_STANDALONE = re.compile(
    r"\b((?:my|his|her|the|a|an)\s+"
    r"(?:(?:old|used|new|blue|green|red|black|white|silver|grey|gray|company)\s+)?"
    r"[A-Za-z0-9][A-Za-z0-9'-]*"
    r"|[A-Za-z]+'s\s+[A-Za-z0-9][A-Za-z0-9'-]*)\b",
    re.I,
)
CLOSED = (
    "parent_of", "partner_of", "owns", "uses", "running_state", "in_shop",
)
_CLOSED = frozenset(CLOSED)
_BOTH = frozenset({"parent_of", "partner_of", "owns", "uses"})
_TEST_HOME = None


def set_home_for_tests(home) -> None:
    global _TEST_HOME
    _TEST_HOME = Path(home) if home is not None else None


def speaker_name() -> str:
    """The name on the profile. Empty when the profile has none."""
    try:
        from . import notebook
    except ImportError:
        from world import notebook
    home = Path(_TEST_HOME) if _TEST_HOME is not None else notebook.profile_home()
    for path in (home / "memories" / "USER.md", home / "USER.md"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        match = re.search(r"user's name is ([A-Za-z][A-Za-z'-]+)", text, re.I)
        if match:
            return match.group(1)
    return ""


def _is_self(token: str) -> bool:
    folded = " ".join(str(token or "").split()).casefold()
    if folded in _SELF or folded == SELF:
        return True
    name = speaker_name()
    return bool(name) and folded == name.casefold()


def _show(token: str) -> str:
    if _is_self(token) or token == SELF:
        return speaker_name() or "I"
    return token or ""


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


def _self_present(said: str, previous: str = "") -> bool:
    blob = set(words(said)) | set(words(previous))
    if blob & _SELF:
        return True
    folded = " ".join(words(said))
    return folded.startswith("i ") or " i " in " " + folded + " "


def _vehicle_head(phrase: str) -> str:
    parts = words(phrase)
    skip = _PRONOUNS | _SELF | _VEHICLE_MOD | {
        "a", "an", "the", "my", "his", "her", "our", "their",
    }
    heads = [part for part in parts if part not in skip and not part.endswith("'s")]
    return heads[-1] if heads else ""


def is_vehicle_phrase(phrase: str) -> bool:
    head = _vehicle_head(phrase)
    if not head:
        return False
    if head in _GENERIC_VEHICLE:
        return True
    if any(ch.isdigit() for ch in head) and any(ch.isalpha() for ch in head):
        return True
    raw = ""
    for token in re.findall(r"[A-Za-z0-9']+", str(phrase or "")):
        if token.casefold().rstrip("'s") == head or token.casefold() == head:
            raw = token
    if raw[:1].isupper() and raw not in _SKIP_NAME:
        return True
    return False


def _vehicles(text: str) -> list:
    found = []
    blob = str(text or "")
    for match in _VEHICLE_AFTER.finditer(blob):
        phrase = " ".join(match.group(1).split())
        if phrase and is_vehicle_phrase(phrase) and phrase not in found:
            found.append(phrase)
    for match in _VEHICLE_STANDALONE.finditer(blob):
        phrase = " ".join(match.group(1).split())
        if phrase and is_vehicle_phrase(phrase) and phrase not in found:
            found.append(phrase)
    for name in _proper(text):
        if any(ch.isdigit() for ch in name) and name not in found:
            found.append(name)
    return found


def his_phrase(token: str, said: str, previous: str = "") -> str:
    """Keep the article he used with a vehicle name."""
    token = " ".join(str(token or "").split())
    if not token:
        return ""
    blob = str(said or "") + " " + str(previous or "")
    match = re.search(
        r"\b((?:a|an|the|his|her|my)\s+)?" + re.escape(token) + r"\b",
        blob,
        re.I,
    )
    if match:
        return match.group(0)
    return token


def _people(text: str) -> list:
    vehicles = {item.casefold() for item in _vehicles(text)}
    heads = {_vehicle_head(item) for item in _vehicles(text)}
    found = []
    for name in _proper(text):
        if name.casefold().endswith("'s"):
            name = name[:-2]
        if name.casefold() in vehicles or name.casefold() in heads:
            continue
        if any(ch.isdigit() for ch in name):
            continue
        if name and name not in found:
            found.append(name)
    return found


def _one(names: list) -> str:
    unique = []
    for name in names:
        if name not in unique:
            unique.append(name)
    if len(unique) == 1:
        return unique[0]
    return ""


def is_role_phrase(token: str) -> bool:
    return bool(set(words(token)) & _ROLE)


def role_plain_name(token: str, said: str, previous: str = "") -> str:
    """A role phrase resolves only to a plain name in the sentence."""
    names = []
    for name in _people(token):
        bare = name[:-2] if name.casefold().endswith("'s") else name
        if bare and bare not in names:
            names.append(bare)
    possessors = {
        part[:-2] for part in re.findall(r"[A-Za-z]+'s", token)
    }
    own_names = [name for name in names if name not in possessors]
    if len(own_names) == 1:
        return own_names[0]
    if set(words(token)) & _ROLE and not own_names:
        pass
    elif len(names) == 1 and not (set(words(token)) & _ROLE):
        return names[0]
    blob = str(said or "") + " " + str(previous or "")
    found = []
    for role in _ROLE:
        pattern = (
            r"\b(?:my|his|her|our|their)\s+(?:\w+\s+)?"
            + re.escape(role)
            + r"\s+([A-Z][A-Za-z'-]+)"
        )
        for match in re.finditer(pattern, blob):
            name = match.group(1)
            if name not in found and name not in _SKIP_NAME:
                found.append(name)
        pattern_pos = re.escape(role) + r"\s+([A-Z][A-Za-z'-]+)"
        for match in re.finditer(pattern_pos, blob):
            name = match.group(1)
            if name not in found and name not in _SKIP_NAME:
                found.append(name)
    if "son" in words(token) or "daughter" in words(token) or "nephew" in words(token):
        named = re.findall(
            r"\b(?:son|daughter|nephew)'s name is ([A-Z][A-Za-z'-]+)",
            blob,
        )
        for name in named:
            if name not in found and name not in _SKIP_NAME:
                found.append(name)
        named = re.findall(
            r"\b(?:son|daughter|nephew) is ([A-Z][A-Za-z'-]+)",
            blob,
        )
        for name in named:
            if name not in found and name not in _SKIP_NAME:
                found.append(name)
    return _one(found)


def is_named_vehicle(phrase: str) -> bool:
    """A specific vehicle name or model, not only a kind."""
    token = " ".join(str(phrase or "").split())
    if not token:
        return False
    head = _vehicle_head(token)
    if head in _GENERIC_VEHICLE and not _proper(token):
        return any(
            any(ch.isdigit() for ch in part) and any(ch.isalpha() for ch in part)
            for part in words(token)
        )
    if _proper(token):
        return True
    return any(
        any(ch.isdigit() for ch in part) and any(ch.isalpha() for ch in part)
        for part in words(token)
    )


def _vehicle_owner(phrase: str, said: str, person: str = "") -> str:
    folded = " ".join(words(phrase))
    if folded.startswith("my ") or " my " in " " + folded + " ":
        return SELF
    possessors = re.findall(r"([A-Za-z]+)'s", str(phrase or ""))
    if len(possessors) == 1 and possessors[0] not in _SKIP_NAME:
        return possessors[0]
    if person:
        return person
    people = _people(said)
    if len(people) == 1:
        return people[0]
    if _self_present(said) and not people:
        return SELF
    return ""


def _article_phrase(phrase: str) -> str:
    """The vehicle name without a leading article or possessive."""
    parts = words(phrase)
    skip = {"a", "an", "the", "my", "his", "her", "our", "their"}
    while parts and parts[0] in skip:
        parts = parts[1:]
    return " ".join(parts)


def _owners_agree(left: str, right: str) -> bool:
    a = str(left or "").casefold()
    b = str(right or "").casefold()
    return not a or not b or a == b


def _mods_agree(left, right) -> bool:
    a = set(left or ())
    b = set(right or ())
    return not a or not b or a == b


def _collapse_article_variants(records: list) -> list:
    """The same vehicle named with a different article is one record.

    Two stored rows with the exact same name stay two.
    """
    kept = []
    for record in records:
        phrase = str(record.get("phrase") or "")
        key = _article_phrase(phrase)
        merged = False
        if key:
            for index, existing in enumerate(kept):
                other = str(existing.get("phrase") or "")
                if phrase.casefold() == other.casefold():
                    continue
                if (
                    key == _article_phrase(other)
                    and (record.get("head") or "") == (existing.get("head") or "")
                    and _owners_agree(record.get("owner") or "", existing.get("owner") or "")
                    and _mods_agree(record.get("mods"), existing.get("mods"))
                ):
                    kept[index] = {
                        "phrase": existing.get("phrase") if existing.get("stored") else (
                            phrase if record.get("stored") else existing.get("phrase")
                        ),
                        "head": existing.get("head") or record.get("head") or "",
                        "mods": existing.get("mods") or record.get("mods") or (),
                        "owner": existing.get("owner") or record.get("owner") or "",
                        "stored": bool(existing.get("stored") or record.get("stored")),
                    }
                    merged = True
                    break
        if not merged:
            kept.append(record)
    return kept


def known_vehicles(previous: str, stored: list | None = None) -> list:
    """Vehicles from the previous message and the store. A stored phrase is not counted twice."""
    blob = str(previous or "")
    owner_guess = ""
    people = _people(blob)
    if len(people) == 1:
        owner_guess = people[0]
    elif _self_present(blob) and not people:
        owner_guess = SELF
    stored_phrases = {
        str(item.get("phrase") or item.get("name") or "").casefold()
        for item in (stored or [])
        if str(item.get("phrase") or item.get("name") or "")
    }
    records = []
    for phrase in _vehicles(blob):
        if phrase.casefold() in stored_phrases:
            continue
        records.append(
            {
                "phrase": phrase,
                "head": _vehicle_head(phrase),
                "mods": tuple(part for part in words(phrase) if part in _VEHICLE_MOD),
                "owner": _vehicle_owner(phrase, blob, owner_guess),
                "stored": False,
            }
        )
    for item in stored or []:
        phrase = str(item.get("phrase") or item.get("name") or "")
        if not phrase:
            continue
        records.append(
            {
                "phrase": phrase,
                "head": _vehicle_head(phrase),
                "mods": tuple(part for part in words(phrase) if part in _VEHICLE_MOD),
                "owner": str(item.get("owner") or ""),
                "stored": True,
            }
        )
    return _collapse_article_variants(records)


def _vehicle_matches(phrase: str, record: dict, person: str) -> bool:
    if person and record.get("owner") and str(record["owner"]).casefold() != person.casefold():
        return False
    head = _vehicle_head(phrase)
    rec_head = record.get("head") or ""
    if not head or not rec_head:
        return False
    if head != rec_head and not (
        head in rec_head.casefold() or rec_head.casefold() in head
    ):
        if not (
            is_named_vehicle(phrase)
            and is_named_vehicle(record.get("phrase") or "")
            and head.casefold() == rec_head.casefold()
        ):
            return False
    mods = tuple(part for part in words(phrase) if part in _VEHICLE_MOD)
    rec_mods = record.get("mods") or ()
    if mods and rec_mods and set(mods) != set(rec_mods):
        return False
    return True


def resolve_vehicle(
    phrase: str,
    person: str,
    said: str,
    previous: str = "",
    stored: list | None = None,
) -> str:
    """One known vehicle, or a new one tied to one person. Else empty."""
    token = " ".join(str(phrase or "").split())
    if not token:
        return ""
    if token.casefold() in {name.casefold() for name in _SKIP_NAME}:
        return ""
    folded = token.casefold()
    if folded in {"it", "they", "them"}:
        found = _vehicles(said) or _vehicles(previous)
        token = _one(found)
        if not token:
            known = known_vehicles(previous, stored)
            token = _one([row["phrase"] for row in known])
        if not token:
            return ""
        folded = token.casefold()
    mentioned = _mentioned(token, said) or _mentioned(token, previous)
    known = known_vehicles(previous, stored)
    known_hit = any(
        token.casefold() == str(record.get("phrase") or "").casefold()
        or _vehicle_head(token) == (record.get("head") or "")
        for record in known
    )
    if not mentioned and not known_hit:
        return ""
    if not is_vehicle_phrase(token) and not is_named_vehicle(token) and not mentioned:
        return ""
    owner = person or _vehicle_owner(token, said, person)
    matches = [record for record in known if _vehicle_matches(token, record, owner)]
    if len(matches) == 1:
        return matches[0].get("phrase") or his_phrase(token, said, previous) or token
    if len(matches) > 1:
        return ""
    if owner:
        return his_phrase(token, said, previous) or token
    if is_named_vehicle(token):
        return his_phrase(token, said, previous) or token
    return ""


def resolve_party(proposed: str, said: str, previous: str, other: str = "") -> str:
    """A name in the clause, I as the self record, or one party the previous message names."""
    token = " ".join(str(proposed or "").split())
    folded = token.casefold()
    if not folded:
        return ""
    if _is_self(token):
        return SELF
    if folded in _ORG or folded.endswith(" company"):
        return ""
    if is_role_phrase(token):
        return role_plain_name(token, said, previous)
    if folded in {"he", "she", "him", "her", "his"}:
        previous_people = _people(previous)
        if other:
            previous_people = [
                name for name in previous_people
                if name.casefold() not in other.casefold()
            ]
        hit = _one(previous_people)
        if hit:
            return hit
        current = _people(said)
        if other:
            current = [
                name for name in current
                if name.casefold() not in other.casefold()
            ]
        hit = _one(current)
        if hit:
            return hit
        role_hit = role_plain_name("my son", said, previous) or role_plain_name(
            "my daughter", said, previous
        )
        return role_hit
    if folded in {"it", "they", "them", "their"}:
        vehicles = _vehicles(said) or _vehicles(previous)
        return _one(vehicles)
    if _mentioned(token, said) or _mentioned(token, previous):
        if folded in _ORG:
            return ""
        if is_role_phrase(token):
            return ""
        return token
    return ""


def render_fact(predicate: str, subject: str, obj: str, said: str = "", ended: bool = False) -> str:
    subject_s = _show(subject) or "someone"
    obj_s = _show(obj) or "something"
    if predicate == "parent_of":
        if subject == SELF:
            return "I am %s's parent." % (obj_s if obj != SELF else "someone")
        if obj == SELF:
            return "%s is my parent." % subject_s
        return "%s is %s's parent." % (subject_s, obj_s)
    if predicate == "partner_of":
        if subject == SELF and obj != SELF:
            return "%s is my partner." % obj_s
        if obj == SELF and subject != SELF:
            return "%s is my partner." % subject_s
        return "%s is %s's partner." % (subject_s, obj_s)
    if predicate == "owns" and ended:
        if subject == SELF:
            return "I no longer own %s." % obj_s
        return "%s no longer owns %s." % (subject_s, obj_s)
    if predicate == "owns":
        if subject == SELF:
            return "I own %s." % obj_s
        return "%s owns %s." % (subject_s, obj_s)
    if predicate == "uses":
        if subject == SELF:
            return "I use %s." % obj_s
        return "%s uses %s." % (subject_s, obj_s)
    if predicate == "running_state":
        return "The condition of %s is: %s" % (obj_s, str(said or "").strip())
    if predicate == "in_shop":
        return "%s is in the shop." % obj_s
    return ""


def _phrase_in(phrase: str, said: str) -> bool:
    cleaned = " ".join(str(phrase or "").split())
    if not cleaned:
        return False
    return re.search(r"\b" + re.escape(cleaned) + r"\b", str(said or ""), re.I) is not None


def _check_token(proposed: str, resolved: str) -> str:
    folded = " ".join(str(proposed or "").split()).casefold()
    if folded in _PRONOUNS:
        return folded
    return resolved


def check_fact(
    predicate: str,
    subject: str,
    obj: str,
    said: str = "",
    ended: bool = False,
    who: str = "",
    what: str = "",
) -> str:
    """The sentence the second check sees. Pronouns stay. I and my stay for the speaker."""
    said_words = words(said)
    subject = _check_token(who, subject)
    obj = _check_token(what, obj)
    # The second check sees the vehicle phrase from the sentence. A stored name
    # can add a color or an article those words did not use.
    if what and _phrase_in(what, said):
        obj = " ".join(str(what).split())
    if who and who.casefold() not in _PRONOUNS and _phrase_in(who, said):
        subject = " ".join(str(who).split())
    if said_words and said_words[0] in {"he", "she", "they"}:
        subject = said_words[0]
    elif set(said_words) & {"he", "she"} and subject not in {"he", "she", "they"}:
        if "he" in said_words:
            subject = "he"
        elif "she" in said_words:
            subject = "she"
    if "it" in said_words and predicate in {"owns", "uses"}:
        obj = "it"
    folded = set(words(said))
    shown_obj = obj if obj not in {SELF} else "I"
    if shown_obj not in {"he", "she", "it", "they", "I"} and not _is_self(obj):
        shown_obj = his_phrase(obj, said) or obj or "something"
    if predicate == "uses" and folded & {"leases", "lease", "leasing"}:
        who_s = "I" if _is_self(subject) or subject in {"I", "i"} else (subject or "someone")
        return "%s leases %s." % (who_s, shown_obj or "something")
    if predicate == "uses" and folded & {"renting", "rents", "rent", "rented"}:
        who_s = "I" if _is_self(subject) or subject in {"I", "i"} else (subject or "someone")
        return "%s is renting %s." % (who_s, shown_obj or "something")
    if predicate == "uses" and ended:
        who_s = "I" if _is_self(subject) or subject in {"I", "i"} else (subject or "someone")
        if folded & {"drives", "drive", "driving", "drove"}:
            if who_s == "I":
                return "I no longer drive %s." % (shown_obj or "something")
            return "%s no longer drives %s." % (who_s, shown_obj or "something")
        if who_s == "I":
            return "I no longer use %s." % (shown_obj or "something")
        return "%s no longer uses %s." % (who_s, shown_obj or "something")
    if predicate == "uses" and folded & {"drives", "drive", "driving", "drove"}:
        if _is_self(subject) or subject in {"I", "i"}:
            return "I drive %s." % (shown_obj or "something")
        who_s = subject or "someone"
        return "%s drives %s." % (who_s, shown_obj or "something")
    if not _is_self(subject) and not _is_self(obj) and subject != SELF and obj != SELF:
        return render_fact(predicate, subject, obj, said, ended=ended)
    if predicate == "parent_of":
        if _is_self(subject) or subject == SELF:
            return "I am %s's parent." % (obj or "someone")
        return "%s is my parent." % (subject or "someone")
    if predicate == "partner_of":
        other = obj if (_is_self(subject) or subject == SELF) else subject
        return "%s is my partner." % (other or "someone")
    if predicate == "owns" and ended:
        return "I no longer own %s." % (shown_obj or "something")
    if predicate == "owns":
        return "I own %s." % (shown_obj or "something")
    if predicate == "uses":
        return "I use %s." % (shown_obj or "something")
    return render_fact(predicate, subject, obj, said, ended=ended)


def is_sale(said: str) -> bool:
    folded = set(words(said))
    return bool(folded & {"sold", "sell", "selling"})


def is_org_subject(who: str, subject: str) -> bool:
    for token in (who, subject):
        folded = " ".join(str(token or "").casefold().split())
        if folded in _ORG or folded.endswith(" company"):
            return True
    return False


def map_predicate(predicate: str, said: str) -> str:
    folded = set(words(said))
    if predicate == "leases" or folded & {"leases", "lease", "renting", "rents", "rent"}:
        return "uses"
    if predicate in {"", "partner_of"} and folded & {"girlfriend", "boyfriend"}:
        return "partner_of"
    return predicate


def _needs_previous(text: str) -> bool:
    return bool(set(words(text)) & (_PRONOUNS | {"yes", "thats", "that's", "right"}))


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
        if not resolve_vehicle(what, resolve_party(who, said, previous, what), said, previous):
            return False
    return True


def decide(
    proposal: dict | None,
    his_words: str = "",
    previous: str = "",
    untrusted: bool = False,
    stored: list | None = None,
) -> dict:
    """claim, note, question, or refusal. The checker never raises a refusal."""
    proposal = proposal or {}
    text = str(his_words or proposal.get("said") or "")
    if _secret(text):
        return {"label": "refusal", "reason": "secret", "parts": []}
    if _request(text):
        return {"label": "refusal", "reason": "request", "parts": []}
    if "?" in text:
        return {"label": "question", "reason": "question", "parts": []}
    predicate = map_predicate(str(proposal.get("predicate") or ""), text)
    if predicate not in _CLOSED:
        return {"label": "note", "reason": "not_a_claim", "parts": []}
    who = str(proposal.get("who") or proposal.get("subject") or "")
    what = str(proposal.get("what") or "")
    said_words = words(text)
    if not who and said_words and said_words[0] in {"he", "she"}:
        who = said_words[0]
    elif not who and "he" in said_words:
        who = "he"
    elif not who and "she" in said_words:
        who = "she"
    subject = resolve_party(who, text, previous, what) if who else ""
    obj = resolve_party(what, text, previous, who) if what else ""
    if is_org_subject(who, subject):
        subject = ""
    if predicate in {"owns", "uses", "running_state", "in_shop"}:
        vehicle_src = what or obj
        if not vehicle_src:
            found = _vehicles(text) or _vehicles(previous)
            vehicle_src = found[0] if len(found) == 1 else ""
        if vehicle_src:
            obj = resolve_vehicle(vehicle_src, subject, text, previous, stored)
        else:
            obj = ""
        if not obj and vehicle_src:
            known = known_vehicles(previous, stored)
            matches = [
                record for record in known
                if _vehicle_matches(vehicle_src, record, subject)
            ]
            if len(matches) > 1:
                kind = _vehicle_head(vehicle_src) or "one"
                return {
                    "label": "note",
                    "reason": "which_vehicle",
                    "parts": [],
                    "ask": "which %s?" % kind,
                }
        if not obj and vehicle_src and not subject:
            kind = _vehicle_head(vehicle_src)
            if kind in _GENERIC_VEHICLE and not is_named_vehicle(vehicle_src):
                return {
                    "label": "note",
                    "reason": "which_vehicle",
                    "parts": [],
                    "ask": "which %s?" % kind,
                }
    if subject and is_role_phrase(subject):
        subject = ""
    if obj and is_role_phrase(obj) and predicate in {"parent_of", "partner_of"}:
        obj = ""
    needs_who = predicate in _BOTH
    if (needs_who and not subject) or not obj:
        return {"label": "note", "reason": "not_in_words", "parts": []}
    sale_ended = is_sale(text) and predicate == "owns"
    prior_ended = str(proposal.get("ended") or "").strip().casefold() in {"1", "true", "yes"} or proposal.get("ended") is True
    ended = sale_ended or prior_ended
    fact = render_fact(predicate, subject, obj, text, ended=sale_ended)
    seen = check_fact(predicate, subject, obj, text, ended=sale_ended, who=who, what=what)
    answer = meaning.agrees(
        text, seen, previous if _needs_previous(text) else "", untrusted=untrusted
    )
    if answer == "unsure":
        answer = meaning.agrees(
            text, seen, previous if _needs_previous(text) else "", untrusted=untrusted
        )
    end_named = False
    if answer != "yes" and prior_ended and not sale_ended and not untrusted:
        seen_end = check_fact(predicate, subject, obj, text, ended=True, who=who, what=what)
        answer = meaning.agrees(
            text, seen_end, previous if _needs_previous(text) else "", untrusted=untrusted
        )
        if answer == "yes":
            end_named = True
            seen = seen_end
            fact = seen_end
    if answer != "yes" and predicate == "parent_of" and who and what:
        swap_subject = resolve_party(what, text, previous, who) if what else ""
        swap_obj = resolve_party(who, text, previous, what) if who else ""
        if swap_subject and swap_obj and not is_role_phrase(swap_subject) and not is_role_phrase(swap_obj):
            swap_seen = check_fact(
                predicate, swap_subject, swap_obj, text, ended=sale_ended, who=what, what=who
            )
            swap_answer = meaning.agrees(
                text, swap_seen, previous if _needs_previous(text) else "", untrusted=untrusted
            )
            if swap_answer == "yes":
                subject = swap_subject
                obj = swap_obj
                who, what = what, who
                seen = swap_seen
                fact = render_fact(predicate, subject, obj, text, ended=sale_ended)
                answer = "yes"
    if answer != "yes":
        return {
            "label": "note",
            "reason": "not_confirmed",
            "parts": [],
            "fact": fact,
        }
    return {
        "label": "claim",
        "reason": "yes",
        "fact": fact,
        "parts": [{"who": subject, "what": obj, "predicate": predicate}],
        "ended": ended,
        "end_named": end_named or sale_ended,
    }
