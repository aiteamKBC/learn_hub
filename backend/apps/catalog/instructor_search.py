"""Rank course titles without extensions, schema changes or external AI calls."""

import heapq
import unicodedata


def normalize_title(value):
    value = unicodedata.normalize("NFKD", value).lower()
    value = "".join(c for c in value if not unicodedata.category(c).startswith("M") and c != "\u0640")
    value = value.translate(str.maketrans({"\u0649": "\u064a", "\u0629": "\u0647", "\u06cc": "\u064a", "\u06a9": "\u0643"}))
    return " ".join("".join(c if c.isalnum() else " " for c in value).split())


def one_typo(a, b):
    """One insertion, deletion, substitution or adjacent transposition."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        differences = [i for i in range(len(a)) if a[i] != b[i]]
        return len(differences) <= 1 or (
            len(differences) == 2 and differences[1] == differences[0] + 1
            and a[differences[0]] == b[differences[1]] and a[differences[1]] == b[differences[0]]
        )
    shorter, longer = (a, b) if len(a) < len(b) else (b, a)
    for i, char in enumerate(shorter):
        if char != longer[i]:
            return shorter[i:] == longer[i + 1:]
    return True


def title_score(title, term):
    if title == term:
        return 0
    words = title.split()
    score = 10
    for token in term.split():
        costs = [0 if word == token else 1 if word.startswith(token) else 2 if token in word
                 else 3 if len(token) >= 4 and one_typo(token, word) else 100 for word in words]
        best = min(costs, default=100)
        if best == 100:
            return None
        score += best
    return min(score, 1 if title.startswith(term) else 2) if term in title else score


def search_courses(rows, query, limit=50):
    term = normalize_title(query.strip()[:100])
    if not term:
        return []

    def matches():
        for row in rows:
            title = normalize_title(row["title"])
            score = title_score(title, term)
            if score is not None:
                yield score, title, str(row["id"]), row

    return [hit[3] for hit in heapq.nsmallest(limit, matches(), key=lambda hit: hit[:3])]
