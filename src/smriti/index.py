"""Transactional sparse index for the current revision of each memory."""
import json

from .retrieval import embed, model, normalized, words


def replace_postings(db, namespace, memory_id, version, content, vector):
    """Replace the current feature weights within the caller's write transaction."""
    terms = words(content)
    projection = model()["projection"]
    support = sum(term in projection for term in terms)
    features = {"w:" + key: weight for key, weight in normalized(terms).items()}
    features.update({"c:" + key: weight for key, weight in vector.items()})
    db.execute("DELETE FROM postings WHERE memory_id=?", (memory_id,))
    db.executemany(
        """INSERT INTO postings(namespace, feature, memory_id, version, weight, support)
           VALUES (?, ?, ?, ?, ?, ?)""",
        ((namespace, key, memory_id, version, weight, support) for key, weight in features.items()),
    )


def query_features(query, method):
    weights = {"c:" + key: weight for key, weight in embed(query).items()}
    if method != "vector":
        weights.update({"w:" + key: weight for key, weight in normalized(words(query)).items()})
    return json.dumps(weights)


# Drive the join from query terms so unrelated documents never enter the score calculation.
SCORES = """
    WITH scores AS (
        SELECT p.memory_id, p.version, MAX(p.support) AS support,
               SUM(CASE WHEN substr(p.feature,1,2)='w:' THEN p.weight * q.value ELSE 0 END) AS lexical,
               SUM(CASE WHEN substr(p.feature,1,2)='c:' THEN p.weight * q.value ELSE 0 END) AS semantic
        FROM json_each(?) AS q
        CROSS JOIN postings AS p
        WHERE p.namespace=? AND p.feature=q.key
        GROUP BY p.memory_id, p.version
    )
"""
