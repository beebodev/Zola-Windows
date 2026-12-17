"""She proposes the parts. Code checks them against his words.

A sentence that does not fit a stage-1 relationship is a plain note.
A refusal is only a secret, or a check the caller already named.
"""

from __future__ import annotations

# Stage 1 relationships and the whole words that support each one.
_STAGE1 = {
    "parent_of": frozenset({"son", "daughter", "child", "father", "mother", "dad", "mom", "parent"}),
    "partner_of": frozenset({"wife", "husband", "partner", "spouse"}),
    "owns": frozenset({"owns", "own", "owned", "bought", "sold"}),
    "uses": frozenset({"drives", "drive", "driving", "uses", "use"}),
    "leases": frozenset({"leases", "lease", "leased"}),
    "running_state": frozenset({"start", "starts", "brakes", "brake", "broken"}),
    "in_shop": frozenset({"shop"}),
}

_PRONOUNS = frozenset({"he", "she", "it", "his", "her", "they", "them"})
_CONFIRM = frozenset({"yes", "thats", "that's", "right", "correct", "ok", "okay"})


def words(text: str) -> list:
    cleaned = []
    for char in str(text or "").casefold():
        cleaned.append(char if char.isalnum() or char == "'" else " ")
    return [word for word in "".join(cleaned).split() if word]


def _secret(text: str) -> bool:
    folded = set(words(text))
    if "password" in folded or "secret" in folded:
        return True
    digits = 0
    for char in str(text or ""):
        if char.isdigit():
            digits += 1
            if digits >= 6:
                return True
        else:
            digits = 0
    return False


def decide(proposal: dict | None, his_words: str = "") -> dict:
    """claim, note, question, or refusal. A miss is a note."""
    proposal = proposal or {}
    text = str(proposal.get("his_words") or his_words or proposal.get("text") or "")
    found = words(text)
    folded = set(found)
    if _secret(text):
        return {"label": "refusal", "reason": "secret"}
    if folded and folded <= _CONFIRM:
        prior = proposal.get("prior")
        if not isinstance(prior, dict):
            return {"label": "question", "reason": "needs_prior"}
        return decide(prior, str(prior.get("his_words") or ""))
    who = str(proposal.get("who") or proposal.get("subject") or "").strip()
    if who.casefold() in _PRONOUNS and not proposal.get("resolved"):
        return {"label": "question", "reason": "unresolved"}
    if "both" in folded:
        return {"label": "question", "reason": "which_one"}
    predicate = str(proposal.get("predicate") or "")
    table = _STAGE1.get(predicate)
    if table is not None and folded & table:
        return {"label": "claim", "reason": predicate}
    if proposal.get("ask") is True:
        return {"label": "question", "reason": "question"}
    return {"label": "note", "reason": "plain"}


def classify(sentence: str) -> str:
    """A bare sentence, with no proposed parts. A secret is refused. Anything else is a note."""
    return decide({"text": sentence}, sentence)["label"]
