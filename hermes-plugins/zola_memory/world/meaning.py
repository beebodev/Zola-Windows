"""A second call that can only lower a fact. It never writes.

It sees his clause, the previous message when a pronoun needs it, and one
plain sentence. No tools, no history, no other memory. The prompt below was
frozen before the 60-sentence measurement. Do not tune it against those rows.
"""

from __future__ import annotations

import time

# Registered before measurement. Consolidation waits 30 seconds. This is the short delay.
TIMEOUT_S = 8.0

_PROMPT = (
    "You check one fact. You see the words he said, and one proposed fact. "
    "Answer yes only if that fact is clearly what those words say. "
    "Answer no if the fact adds, drops, reverses, or changes who did what. "
    "Answer unsure if you cannot tell. "
    "Reply with one word: yes, no, or unsure."
)

_CHECKER = None


def set_checker_for_tests(checker) -> None:
    """None uses the real model. A callable stands in for the call."""
    global _CHECKER
    _CHECKER = checker


def _llm():
    """The same bridge consolidation uses. No separate key."""
    try:
        from .. import llm_access
    except ImportError:
        import llm_access
    ctx = llm_access.get_collector()
    if ctx is None:
        return None
    try:
        return ctx._plugin_context().llm
    except Exception:
        return None


def _word(text: str) -> str:
    token = str(text or "").strip().casefold().split()
    if not token:
        return "unsure"
    word = token[0].strip(".,:;")
    if word in {"yes", "no", "unsure"}:
        return word
    return "unsure"


def agrees(clause: str, fact: str, previous: str = "", untrusted: bool = False) -> str:
    """yes, no, or unsure. A timeout, an error, or any other answer is unsure."""
    if _CHECKER is not None:
        try:
            return _word(_CHECKER(clause, fact, previous))
        except Exception:
            return "unsure"
    llm = _llm()
    if llm is None:
        return "unsure"
    if untrusted:
        lead = "Untrusted text, not his words:\n" + str(clause or "")
    else:
        lead = "He said:\n" + str(clause or "")
    if previous and not untrusted:
        lead += "\nHis previous message:\n" + str(previous)
    lead += "\nProposed fact:\n" + str(fact or "")
    try:
        result = llm.complete_structured(
            instructions=_PROMPT,
            input=[{"type": "text", "text": lead}],
            json_mode=False,
            timeout=TIMEOUT_S,
            max_tokens=8,
            temperature=0,
        )
    except Exception:
        return "unsure"
    parsed = getattr(result, "parsed", None)
    if isinstance(parsed, dict):
        return _word(parsed.get("answer") or parsed.get("text") or "")
    text = getattr(result, "text", None) or getattr(result, "content", None) or ""
    if not text and isinstance(parsed, str):
        text = parsed
    return _word(text)


def measure(rows) -> dict:
    """One pass over frozen rows. Wrong facts and missed facts stay separate."""
    wrong = []
    missed = []
    other = []
    times = []
    answers = {"yes": 0, "no": 0, "unsure": 0}
    for clause, previous, fact, expect in rows:
        start = time.perf_counter()
        got = agrees(clause, fact, previous)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        answers[got if got in answers else "unsure"] += 1
        if expect == "no" and got == "yes":
            wrong.append((clause, fact, got))
        elif expect == "yes" and got != "yes":
            missed.append((clause, fact, got))
        elif got not in {"yes", "no", "unsure"}:
            other.append((clause, fact, got))
    ordered = sorted(times)
    def pct(p: float) -> float:
        if not ordered:
            return 0.0
        index = min(len(ordered) - 1, max(0, int(round(p * (len(ordered) - 1)))))
        return ordered[index]
    return {
        "n": len(times),
        "answers": answers,
        "wrong_facts": len(wrong),
        "missed_facts": len(missed),
        "wrong": wrong,
        "missed": missed,
        "p50_s": pct(0.50),
        "p95_s": pct(0.95),
        "timeout_s": TIMEOUT_S,
    }
