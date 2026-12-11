"""Classify short memories and parse explicit, single-valued assertions."""
from functools import lru_cache
from importlib.resources import files
import json
import re

from .retrieval import dot, normalized, words


@lru_cache(maxsize=1)
def category_vectors():
    return json.loads(files("smriti").joinpath("models","categories.json").read_text(encoding="utf-8"))


def classify(content):
    vector=normalized(words(content))
    scores={category:dot(vector,prototype) for category,prototype in category_vectors().items()}
    best=max(scores,key=scores.get)
    # Unrecognized prose is retained as an unverified semantic memory.
    return best if scores[best]>0 else "semantic"


def parse_claim(content,start,end=None):
    if start is None:
        return None
    match=re.fullmatch(r"\s*([^:\n]{1,300})\s*::\s*([^=\n]{1,300})\s*=\s*([^\n]{1,300})\s*",content)
    if not match:
        return None
    return dict(zip(("subject","relation","value"),(v.strip() for v in match.groups())),
                valid_from=start,valid_until=end)
