"""Estimate term-to-concept weights from labeled examples and tune lexical fusion on dev queries."""
from collections import Counter, defaultdict
import hashlib
import json
from math import log
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from smriti.retrieval import dot, embed, fused, normalized, words


def train():
    path = ROOT/"datasets/concept_train.json"
    examples = json.loads(path.read_text(encoding="utf-8"))
    dev = json.loads((ROOT/"datasets/rank_dev.json").read_text(encoding="utf-8"))
    counts = defaultdict(Counter)
    groups = set()
    for row in examples:
        topic = row["group"]
        groups.add(topic)
        for term in words(row["text"]):
            counts[term][topic] += 1
    # Inverse group frequency suppresses vocabulary shared by many concepts.
    projection = {term:{k:round(log(1+c)*log((1+len(groups))/(len(topics)+0.5)),8)
                        for k,c in topics.items()} for term,topics in counts.items()}
    params = {"version":2, "training_sha256":hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest(), "projection":projection}
    corpus = [(d["id"], normalized(words(d["content"])), embed(d["content"],params)) for d in dev["documents"]]
    cases = []
    for q in dev["queries"]:
        terms, vector = normalized(words(q["text"])), embed(q["text"],params)
        cases.append(([(k,dot(terms,t),dot(vector,v)) for k,t,v in corpus],q["relevant"]))
    def quality(weight):
        rr = 0.0
        for candidates, truth in cases:
            scores = fused(candidates,"hybrid",weight)
            ordered = sorted((k for k,s in scores.items() if s>0),key=lambda k:(-scores[k],k))
            rr += next((1/i for i,k in enumerate(ordered,1) if k in truth),0)
        return rr, -abs(weight-0.5)
    params["lexical_weight"] = max((i/10 for i in range(1,10)),key=quality)
    return params


if __name__ == "__main__":
    target = ROOT/"src/smriti/models/retrieval.json"
    target.write_text(json.dumps(train(), sort_keys=True, separators=(",",":"))+"\n", encoding="utf-8")
    categories=json.loads((ROOT/"datasets/category_train.json").read_text(encoding="utf-8"))
    vectors={}
    for label,texts in categories.items():
        terms=Counter()
        for text in texts:
            terms.update(words(text))
        vectors[label]=normalized(terms)
    (target.parent/"categories.json").write_text(json.dumps(vectors,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    print(target.name)
