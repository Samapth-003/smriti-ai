"""Structured, evidence-linked facts with half-open validity intervals."""


def normalize_claim(claim, text, timestamp):
    if claim is None:
        return None
    if not isinstance(claim, dict) or "valid_from" not in claim or claim.keys()-{
        "subject","relation","value","valid_from","valid_until"
    }:
        raise ValueError("A claim requires subject, relation, value and valid_from.")
    subject, relation, value = (text(claim.get(k),k,300) for k in ("subject","relation","value"))
    start, end = timestamp(claim.get("valid_from")),timestamp(claim.get("valid_until"))
    if start is None or (end is not None and end<=start):
        raise ValueError("A claim needs an increasing validity interval.")
    return subject.casefold(), relation.casefold(), value, start, end
