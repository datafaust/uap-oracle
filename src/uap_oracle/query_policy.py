"""Bounded follow-only query alternatives and post-reranking rank fusion."""
import hashlib
import json
import re
from copy import deepcopy
from typing import Literal

QueryPolicy = Literal["off", "follow-flights-v1"]
DEFAULT_QUERY_POLICY: QueryPolicy = "off"
RRF_K = 60
AIRCRAFT = re.compile(r"\baircraft\b", re.I)
FOLLOW = re.compile(r"\bfollow(?:s|ed|ing)?\b", re.I)


def policy_identity(profile: QueryPolicy):
    if profile not in ("off", "follow-flights-v1"):
        raise ValueError(f"unknown query policy: {profile}")
    return {"profile": profile,
            "rules_sha256": hashlib.sha256(json.dumps([AIRCRAFT.pattern, FOLLOW.pattern, "flights", RRF_K]).encode()).hexdigest()
            if profile != "off" else None}


def formulations(query: str, profile: QueryPolicy):
    policy_identity(profile)
    if profile != "off" and AIRCRAFT.search(query) and FOLLOW.search(query):
        return [query, AIRCRAFT.sub(lambda m: "Flights" if m.group()[0].isupper() else "flights", query)]
    return [query]


def union_candidates(pools):
    # The original query's parent chunk wins when formulations choose different chunks of a document.
    docs = {}
    for pool in pools:
        for item in pool:
            docs.setdefault(item["document_id"], item)
    return list(docs.values())


def fuse_reranked(rankings, limit):
    if not rankings:
        raise ValueError("rank fusion needs at least one ranking")
    ids = [r["document_id"] for r in rankings[0]]
    if len(ids) != len(set(ids)) or any({r["document_id"] for r in rs} != set(ids) or len(rs) != len(ids) for rs in rankings):
        raise ValueError("rank fusion requires identical unique-document pools")
    positions = [{r["document_id"]: i for i, r in enumerate(rs, 1)} for rs in rankings]
    scores = [{r["document_id"]: r["rerank_score"] for r in rs} for rs in rankings]
    output = []
    for item in rankings[0]:
        doc = item["document_id"]
        result = deepcopy(item)
        result["rerank_ranks"] = [p[doc] for p in positions]
        result["rerank_scores"] = [s[doc] for s in scores]
        result["fusion_score"] = sum(1 / (RRF_K + rank) for rank in result["rerank_ranks"])
        output.append(result)
    return sorted(output, key=lambda r: (-r["fusion_score"], positions[0][r["document_id"]], r["document_id"]))[:limit]
