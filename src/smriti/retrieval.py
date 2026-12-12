"""Learned concept vectors and lexical fusion for local memory retrieval."""
from collections import Counter
from functools import lru_cache
from importlib.resources import files
import hashlib
import json
from math import sqrt
import re

STOP = frozenset("a an the this these that on at when why what where who how as do does did must its for and or of be is are was were before after will my our with their which in from more by to has have took new should can per as into much".split())
# Normalize common long forms and abbreviations consistently at training and query time.
ALIASES = {"examination": "exam", "automobile": "car", "aeroplane": "airplane",
           "organisation": "organization", "centre": "center", "kilometre": "kilometer"}
MODES = ("keyword", "vector", "hybrid", "rrf", "rerank")


def words(text):
    terms = []
    for word in re.findall(r"[^\W_]+", text.casefold()):
        if word in STOP:
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us")):
            word = word[:-1]
        terms.append(ALIASES.get(word, word))
    return Counter(terms)


def normalized(vector):
    length = sqrt(sum(v*v for v in vector.values()))
    return {k: v/length for k,v in vector.items()} if length else {}


def dot(a, b):
    return sum(v*b.get(k, 0.0) for k,v in a.items())


@lru_cache(maxsize=1)
def model():
    return json.loads(files("smriti").joinpath("models","retrieval.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def model_digest():
    return hashlib.sha256(files("smriti").joinpath("models","retrieval.json").read_bytes()).hexdigest()


def embed(text, parameters=None):
    params = model() if parameters is None else parameters
    vector = Counter()
    for term, count in words(text).items():
        for topic, weight in params["projection"].get(term, {}).items():
            vector[topic] += count * weight
    return normalized(vector)


def fused(candidates, method, lexical_weight):
    """Candidates contain a stable ID, keyword cosine and learned vector cosine."""
    if method == "rrf":
        ranks = Counter()
        for column in (1, 2):
            previous, dense_rank = None, 0
            for position, row in enumerate(sorted(candidates, key=lambda r: -r[column]), 1):
                if row[column] <= 0:
                    break
                if row[column] != previous:
                    dense_rank, previous = position, row[column]
                ranks[row[0]] += 1.0/(60+dense_rank)
        return ranks
    weights = {"keyword": 1.0, "vector": 0.0, "hybrid": lexical_weight}
    weight = weights[method]
    return {key: weight*lexical+(1-weight)*semantic for key,lexical,semantic in candidates}
