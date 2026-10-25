"""轻量 TF-IDF：可版本化词表/IDF、稀疏向量与余弦相似度。

只处理英文标题与摘要；不在每次用户刷新时重新拟合。
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[a-z][a-z0-9'-]{1,}")
PREPROCESSOR_VERSION = "tfidf-en-v1"

STOPWORDS = frozenset(
    """
    a about above after again against all am an and any are as at be because
    been before being below between both but by can could did do does doing
    down during each few for from further had has have having he her here hers
    herself him himself his how i if in into is it its itself just me more most
    my myself no nor not now of off on once only or other our ours ourselves out
    over own same she should so some such than that the their theirs them
    themselves then there these they this those through to too under until up
    very was we were what when where which while who whom why will with would
    you your yours yourself yourselves
    """.split()
)


@dataclass(frozen=True)
class TfidfModel:
    vocabulary: list[str]
    idf: list[float]
    index: dict[str, int]


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    return [
        token
        for token in TOKEN_RE.findall(text.lower())
        if token not in STOPWORDS
    ]


def fit_tfidf(documents: list[str], max_features: int = 20000) -> TfidfModel:
    document_count = len(documents)
    df: Counter[str] = Counter()
    for document in documents:
        df.update(set(tokenize(document)))
    candidates = [
        (term, frequency)
        for term, frequency in df.items()
        if frequency >= 2 or document_count < 100
    ]
    candidates.sort(key=lambda item: (-item[1], item[0]))
    vocabulary = [term for term, _ in candidates[:max_features]]
    idf = [
        math.log((1 + document_count) / (1 + df[term])) + 1.0
        for term in vocabulary
    ]
    return TfidfModel(
        vocabulary=vocabulary,
        idf=idf,
        index={term: position for position, term in enumerate(vocabulary)},
    )


def model_from_payload(vocabulary: list[str], idf: list[float]) -> TfidfModel:
    return TfidfModel(
        vocabulary=list(vocabulary),
        idf=[float(value) for value in idf],
        index={term: position for position, term in enumerate(vocabulary)},
    )


def vectorize(text: str | None, model: TfidfModel) -> dict[int, float]:
    counts = Counter(tokenize(text))
    if not counts:
        return {}
    weights: dict[int, float] = {}
    for term, count in counts.items():
        position = model.index.get(term)
        if position is None:
            continue
        weights[position] = (1.0 + math.log(count)) * model.idf[position]
    norm = math.sqrt(sum(value * value for value in weights.values()))
    if norm == 0:
        return {}
    return {position: value / norm for position, value in weights.items()}


def combine(vectors: list[tuple[dict[int, float], float]]) -> dict[int, float]:
    combined: dict[int, float] = {}
    for vector, weight in vectors:
        if not vector or weight <= 0:
            continue
        for position, value in vector.items():
            combined[position] = combined.get(position, 0.0) + value * weight
    norm = math.sqrt(sum(value * value for value in combined.values()))
    if norm == 0:
        return {}
    return {position: value / norm for position, value in combined.items()}


def cosine(left: dict[int, float], right: dict[int, float]) -> float:
    if not left or not right:
        return 0.0
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(position, 0.0) for position, value in left.items())


def article_text(title: str, summary: str | None) -> str:
    return f"{title}\n{summary or ''}"
