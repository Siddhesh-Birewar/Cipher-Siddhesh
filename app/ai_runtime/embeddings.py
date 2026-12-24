"""Local Nomic Embed Text v1.5 embedding and CIPHER guidance retrieval."""

import math
from typing import Any

from app.ai_runtime.model_manager import AIRuntimeManager

CIPHER_CATEGORY_GUIDANCE: list[dict[str, str]] = [
    {
        "id": "sanitation_waste",
        "title": "Public Sanitation & Illegal Waste Dumping",
        "text": "Illegal dumping of household garbage, plastic waste, foul smell, uncollected trash, municipal solid waste management.",
    },
    {
        "id": "streetlights_electricity",
        "title": "Electricity & Streetlight Maintenance",
        "text": "Non-functional streetlights, dark roads, electrical pole fault, municipal electrical department.",
    },
    {
        "id": "water_drainage",
        "title": "Water Supply & Blocked Stormwater Drainage",
        "text": "Contaminated drinking water, pipeline leak, blocked roadside drain, waterlogging, public works department.",
    },
    {
        "id": "cyber_fraud",
        "title": "Cybercrime & Online Financial Fraud",
        "text": "Unauthorized UPI payment, phishing link, OTP scam, customer support impersonation, hacked social media account, cybercrime police.",
    },
    {
        "id": "women_safety_harassment",
        "title": "Women Safety, Stalking & Public Harassment",
        "text": "Stalking, public harassment, intimidation, unsafe public space, police women safety cell.",
    },
    {
        "id": "roads_playgrounds",
        "title": "Roads, Footpaths & Public Playgrounds",
        "text": "Potholes, damaged road surface, broken playground swings and slides, exposed metal hazards.",
    },
]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


async def retrieve_category_guidance(
    query: str,
    ai_runtime: AIRuntimeManager,
    *,
    top_k: int = 2,
) -> list[dict[str, Any]]:
    """Retrieve top-k CIPHER grievance guidance entries using nomic-embed-text:v1.5."""
    docs = [f"search_document: {item['title']} - {item['text']}" for item in CIPHER_CATEGORY_GUIDANCE]
    q_input = f"search_query: {query.strip()}"
    embeddings = await ai_runtime.embed_serialized([q_input, *docs])
    if len(embeddings) != len(docs) + 1:
        return []
    q_vec = embeddings[0]
    scored: list[tuple[float, dict[str, str]]] = []
    for item, doc_vec in zip(CIPHER_CATEGORY_GUIDANCE, embeddings[1:]):
        scored.append((cosine_similarity(q_vec, doc_vec), item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [
        {"id": item["id"], "title": item["title"], "score": round(score, 4)}
        for score, item in scored[:top_k]
    ]
