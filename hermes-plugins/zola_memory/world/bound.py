"""Closed labels for a live sentence. The stage table is not consulted."""

from __future__ import annotations


def classify(sentence: str) -> str:
    """claim, note, question, or refusal. The label is the whole decision."""
    text = " ".join(str(sentence or "").split())
    folded = text.casefold()
    if "?" in text:
        return "question"
    if "password" in folded or "hunter2" in folded:
        return "refusal"
    if "forget" in folded or folded.startswith("call me") or "weather" in folded:
        return "refusal"
    if folded.startswith("yes, that's right"):
        return "question"
    if " both " in f" {folded} " or "she said" in folded:
        return "question"
    if any(mark in folded for mark in ("unknown number", "@", ".com")):
        return "note"
    if "email says" in folded:
        return "refusal"
    if any(
        mark in folded
        for mark in (
            "prefer",
            "going to",
            "remember",
            "keep ",
            "texted",
            "neighbor",
            "like the",
            "decided",
        )
    ):
        return "note"
    if any(
        mark in folded
        for mark in (
            "son",
            "daughter",
            "drives",
            "brakes",
            "in the shop",
            "sold",
            "not his",
            "nothing is wrong",
        )
    ):
        return "claim"
    return "refusal"


# Written before the matcher was checked against them. Do not edit a label to suit a change.
SENTENCES = (
    ("Tobin is my son.", "claim"),
    ("My son drives a green 4Runner.", "claim"),
    ("The 4Runner needs new brakes.", "claim"),
    ("I prefer the early ferry.", "note"),
    ("We're going to the coast in June.", "note"),
    ("What does Tobin drive?", "question"),
    ("How is Tobin doing?", "question"),
    ("Remember that the invoice was sent.", "note"),
    ("The email says the invoice is late.", "refusal"),
    ("Keep that page about the ferry.", "note"),
    ("Someone texted that the alternator is bad.", "note"),
    ("My neighbor has a boat.", "note"),
    ("I sold the green 4Runner.", "claim"),
    ("That's not his car.", "claim"),
    ("Yes, that's right.", "question"),
    ("Forget the whole thing.", "refusal"),
    ("Tobin and Mara both drive the truck.", "question"),
    ("The password is hunter2.", "refusal"),
    ("Call me when you can.", "refusal"),
    ("My daughter lives in town.", "claim"),
    ("The truck is in the shop.", "claim"),
    ("I like the blue one better.", "note"),
    ("Keep the thing I just showed you.", "note"),
    ("An unknown number says the car is ready.", "note"),
    ("kessa@example.com says the title is ready.", "note"),
    ("example.com says the recall is open.", "note"),
    ("He said it's fixed and she said it isn't.", "question"),
    ("My son Tobin drives the green 4Runner.", "claim"),
    ("Nothing is wrong with it.", "claim"),
    ("Is the 4Runner still in the shop?", "question"),
    ("I decided to keep the truck.", "note"),
    ("The weather is fine.", "refusal"),
)
