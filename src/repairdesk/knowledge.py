"""Small, local retrieval-augmented QA: rank passages and quote a grounded answer or abstain."""

import json
import math
import re
import unicodedata
from collections import Counter
from functools import cache
from importlib.resources import files

STOP = set(
    [
        "a",
        "an",
        "the",
        "is",
        "are",
        "what",
        "how",
        "much",
        "do",
        "does",
        "i",
        "me",
        "my",
        "it",
        "for",
        "of",
        "on",
        "can",
        "please",
        "your",
        "you",
        "tell",
        "available",
    ]
)
SYNONYMS = {
    "inspections": "inspection",
    "diagnostic": "inspection",
    "diagnostics": "inspection",
    "charge": "fee",
    "charges": "fee",
    "fees": "fee",
    "cost": "fee",
    "price": "fee",
    "amount": "fee",
    "costs": "fee",
    "visiting": "visit",
    "canceling": "cancel",
    "cancelling": "cancel",
    "cancellation": "cancel",
    "reschedule": "rescheduling",
    "slots": "slot",
    "times": "time",
    "windows": "slot",
    "appointments": "appointment",
}
MIXED = re.compile(r"\b(and|also|plus|except|not|excluding|or|without)\b|और|अथवा|नहीं")


def normalize(s: str) -> str:
    return " ".join(
        re.sub(r"[?!.।]+$", "", unicodedata.normalize("NFKC", s).strip().casefold()).split()
    )


def tokens(s):
    # Splitting on whitespace preserves Devanagari combining marks.
    s = re.sub(r"[,;:?!./()]+", " ", normalize(s))
    return [SYNONYMS.get(t, t) for t in s.split() if t not in STOP]


@cache
def corpus():
    documents = json.loads(
        files("repairdesk").joinpath("resources/knowledge.json").read_text("utf-8")
    )
    aliases = [
        (doc, tokens(example), normalize(example))
        for doc in documents
        for example in doc["aliases"]
    ]
    df = Counter(t for _, v, _ in aliases for t in set(v))
    weights = {t: math.log((1 + len(aliases)) / (1 + n)) + 1 for t, n in df.items()}
    return aliases, weights


def similarity(q, reference, idf):
    a = Counter(q)
    b = Counter(reference)
    numerator = sum(v * b[k] * idf.get(k, 1) ** 2 for k, v in a.items())
    norm_a = math.sqrt(sum((v * idf.get(k, 1)) ** 2 for k, v in a.items()))
    norm_b = math.sqrt(sum((v * idf.get(k, 1)) ** 2 for k, v in b.items()))
    return numerator / (norm_a * norm_b) if norm_a and norm_b else 0.0


def retrieve(question: str) -> dict:
    miss = {
        "matched": False,
        "source": None,
        "answer": "The mock FAQ and price list do not answer that. A person will check.",
    }
    q = normalize(question)
    aliases, idf = corpus()
    for doc, _, phrase in aliases:
        if q == phrase:
            return {"matched": True, "source": doc["id"], "answer": doc["answer"]}
    terms = tokens(q)
    if MIXED.search(q) or not terms or any(t not in idf for t in terms):
        return miss
    # Do not quote money on fragmentary questions such as "fee?" or "inspection".
    if len(set(terms)) == 1 and not ("how much" in q and terms == ["inspection"]):
        return miss
    rank = {}
    for doc, ref, _ in aliases:
        score = similarity(terms, ref, idf)
        if score > rank.get(doc["id"], (0, None))[0]:
            rank[doc["id"]] = (score, doc)
    best = sorted(rank.values(), key=lambda x: -x[0])
    if not best or best[0][0] < 0.78 or (len(best) > 1 and best[0][0] - best[1][0] < 0.16):
        return miss
    doc = best[0][1]
    return {"matched": True, "source": doc["id"], "answer": doc["answer"]}
