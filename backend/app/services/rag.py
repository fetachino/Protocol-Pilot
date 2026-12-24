"""Retrieval-augmented answers with page citations.

Chunks are embedded with a small deterministic hashing embedder so the demo
runs offline. PostgreSQL stores the vectors in a pgvector column; SQLite keeps
them as JSON and uses Python cosine similarity. Every answer returns a page
and quote, or says that no clear answer was found.

Retrieval mixes vector similarity with a small keyword and synonym score.
That keeps answers grounded in the exact protocol sentence even without a
paid embedding model.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
import time

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from ..citations import clean_space
from ..config import get_settings
from ..models import Chunk, Protocol, ProtocolVersion, Rule
from ..observability import record_audit, record_metric
from .extractor import _page_lines

logger = logging.getLogger("protocolpilot.rag")

EMBEDDING_DIM = 384
TOKEN_RE = re.compile(r"[a-z0-9]+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "how", "if", "in", "is", "it", "of", "on", "or", "should", "that",
    "the", "this", "to", "what", "when", "where", "which", "who", "why", "with",
    "would", "could", "please", "tell", "me", "about", "any", "there", "their",
}
# Simple question-word hints that map to words used in protocols.
SYNONYMS = {
    "range": ["between"],
    "limit": ["older", "least"],
    "minimum": ["least"],
    "min": ["least"],
    "maximum": ["most"],
    "max": ["most"],
    "often": ["every", "each", "within"],
    "frequency": ["every", "each", "within"],
    "call": ["contact", "report", "send"],
    "contact": ["report", "send"],
    "stop": ["hold", "discontinue"],
    "stopping": ["hold", "discontinue"],
    "criteria": ["criterion"],
    "reports": ["report"],
    "reported": ["report"],
    "allowed": ["eligible", "inclusion", "least"],
    "requires": ["must"],
    "require": ["must"],
}


def _stem(token: str) -> str:
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and len(token) > 3 and not token.endswith(("ss", "us", "is", "ous", "as")):
        return token[:-1]
    return token


def embed_text(text: str) -> list[float]:
    """Create a normalized 384-dimension hashing vector for text."""
    tokens = TOKEN_RE.findall((text or "").lower())
    terms = list(tokens) + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
    vector = [0.0] * EMBEDDING_DIM
    for term in terms:
        digest = hashlib.blake2b(term.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "little") % EMBEDDING_DIM
        weight = 1.5 if "_" in term else 1.0
        vector[index] += weight
    norm = math.sqrt(sum(value * value for value in vector))
    if norm > 0:
        vector = [round(value / norm, 6) for value in vector]
    return vector


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity for two small vectors."""
    if not a or not b:
        return 0.0
    size = min(len(a), len(b))
    dot = sum(float(a[i]) * float(b[i]) for i in range(size))
    norm_a = math.sqrt(sum(float(x) * float(x) for x in a[:size]))
    norm_b = math.sqrt(sum(float(x) * float(x) for x in b[:size]))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def chunk_pages(pages: list[str]) -> list[dict]:
    """Split each page into small overlapping chunks for retrieval."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=340,
        chunk_overlap=50,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[dict] = []
    for page_number, page_text in enumerate(pages, start=1):
        text = "\n".join(_page_lines(page_text))
        if not text.strip():
            continue
        for piece in splitter.split_text(text):
            piece = clean_space(piece)
            if len(piece) < 20:
                continue
            chunks.append({"page": page_number, "chunk_index": len(chunks), "text": piece})
    return chunks


def index_chunks(db: Session, protocol_id: int, version_id: int, pages: list[str]) -> list[Chunk]:
    """Chunk, embed, and store all pages for one version."""
    rows: list[Chunk] = []
    for item in chunk_pages(pages):
        chunk = Chunk(
            protocol_id=protocol_id,
            version_id=version_id,
            page=item["page"],
            chunk_index=item["chunk_index"],
            text=item["text"],
            embedding=embed_text(item["text"]),
        )
        db.add(chunk)
        rows.append(chunk)
    db.flush()
    return rows


def _base_tokens(text: str) -> list[str]:
    return [
        token
        for token in TOKEN_RE.findall((text or "").lower())
        if token not in STOPWORDS and (len(token) > 1 or token.isdigit())
    ]


def _query_tokens(text: str) -> list[str]:
    """Content tokens plus simple synonym hints, all stemmed."""
    base = _base_tokens(text)
    terms = [_stem(token) for token in base]
    lower = (text or "").lower()
    for key, values in SYNONYMS.items():
        if re.search(rf"\b{re.escape(key)}\b", lower):
            terms.extend(_stem(value) for value in values)
    seen: set[str] = set()
    unique: list[str] = []
    for term in terms:
        if term not in seen:
            seen.add(term)
            unique.append(term)
    return unique


def _text_token_set(text: str) -> set[str]:
    return {_stem(token) for token in TOKEN_RE.findall((text or "").lower())}


def _lexical_score(question: str, text: str) -> float:
    terms = _query_tokens(question)
    if not terms:
        return 0.0
    tokens = _text_token_set(text)
    hits = sum(1 for term in terms if term in tokens)
    return hits / len(terms)


def _vector_candidates(db: Session, version_id: int, query_vector: list[float], limit: int) -> list[tuple[Chunk, float]]:
    settings = get_settings()
    if settings.is_postgres:
        try:
            rows = (
                db.query(Chunk)
                .filter(Chunk.version_id == version_id)
                .order_by(Chunk.embedding.cosine_distance(query_vector))
                .limit(limit)
                .all()
            )
            return [(row, max(0.0, 1.0 - float(row.embedding.cosine_distance(query_vector)))) for row in rows]
        except Exception as exc:  # pragma: no cover - fallback for unusual Postgres setups
            logger.warning("pgvector_query_failed_falling_back", extra={"error": str(exc)})
    rows = db.query(Chunk).filter(Chunk.version_id == version_id).all()
    scored = [(row, cosine(query_vector, row.embedding or [])) for row in rows]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:limit]


def retrieve(db: Session, version_id: int, question: str, top_k: int = 4) -> list[dict]:
    """Return re-ranked chunks with vector and lexical scores."""
    # Fetch a wide vector candidate set, then let keyword and synonym scores refine it.
    fetch = max(top_k * 10, 48)
    candidates = _vector_candidates(db, version_id, embed_text(question), fetch)
    results: list[dict] = []
    for chunk, vector_score in candidates:
        lexical = _lexical_score(question, chunk.text)
        final = 0.40 * vector_score + 0.60 * lexical
        results.append(
            {
                "chunk": chunk,
                "page": chunk.page,
                "text": chunk.text,
                "vector_score": round(vector_score, 4),
                "lexical_score": round(lexical, 4),
                "score": round(final, 4),
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def _sentence_tokens(text: str) -> list[str]:
    return [_stem(token) for token in TOKEN_RE.findall((text or "").lower())]


def _best_sentence(question: str, text: str) -> tuple[str, float]:
    """Pick the sentence in a chunk that best answers the question."""
    terms = _query_tokens(question)
    term_set = set(terms)
    base_terms = [_stem(token) for token in _base_tokens(question)]
    bigrams = [(a, b) for a, b in zip(base_terms, base_terms[1:])]
    best_sentence = ""
    best_score = -1.0
    for sentence in SENTENCE_RE.split(text.replace("\n", " ")):
        sentence = clean_space(sentence)
        if len(sentence) < 18:
            continue
        lower = sentence.lower()
        if lower.startswith(("protocol ht-", "protocolpilot synthetic", "synthetic data only", "page ")):
            continue
        # Skip intros that point to a list or a rule, such as "as described below".
        if "below" in lower and not re.search(r"\d", lower):
            continue
        if any(phrase in lower for phrase in ("must follow these safety rules", "must meet every inclusion criterion", "these rules apply to data entry", "the study objectives are met")):
            continue
        tokens = _sentence_tokens(lower)
        token_set = set(tokens)
        overlap = len(term_set & token_set)
        phrase_bonus = 0.0
        for first, second in bigrams:
            for index in range(len(tokens) - 1):
                if tokens[index] == first and tokens[index + 1] == second:
                    phrase_bonus += 1.0
                    break
        score = overlap + phrase_bonus - len(sentence) / 5000
        if score > best_score:
            best_sentence, best_score = sentence, score
    return best_sentence, max(0.0, best_score)


def _section_for_page(db: Session, version_id: int, page: int) -> str | None:
    rule = db.query(Rule).filter(Rule.version_id == version_id, Rule.page == page).first()
    return rule.section if rule else None


def _not_found(db: Session, protocol: Protocol, version: ProtocolVersion, question: str, reason: str, latency_ms: float, actor: str, extra: dict | None = None) -> dict:
    answer = "I could not find a clear answer in the active protocol. A human reviewer should check the source document."
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor=actor,
        action="answer_not_found",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=answer,
        details={"question": question, "reason": reason, **(extra or {})},
        citations=[],
        confidence=0.0,
    )
    record_metric(db, stage="rag_answer", latency_ms=latency_ms, protocol_id=protocol.id, version_id=version.id, meta={"found": False})
    return {"answer": answer, "citations": [], "confidence": 0.0, "found": False, "latency_ms": round(latency_ms, 2)}


def answer_question(
    db: Session,
    protocol: Protocol,
    version: ProtocolVersion,
    question: str,
    top_k: int = 4,
    actor: str = "ProtocolPilot RAG",
) -> dict:
    """Answer a question with one cited sentence, or refuse clearly."""
    started = time.perf_counter()
    question = clean_space(question)
    top_k = max(2, min(int(top_k), 8))
    candidates = retrieve(db, version.id, question, top_k=top_k)
    best = candidates[0] if candidates else None
    best_lexical = best["lexical_score"] if best else 0.0
    best_score = best["score"] if best else 0.0
    vector_ok = bool(best and best["lexical_score"] >= 0.34 and best["vector_score"] >= 0.62)

    if best is None or (best_lexical < 0.45 and not vector_ok):
        latency_ms = (time.perf_counter() - started) * 1000
        return _not_found(
            db, protocol, version, question, "no relevant protocol text", latency_ms, actor,
            extra={"best_lexical": best_lexical, "best_score": best_score, "chunks_checked": len(candidates)},
        )

    # Look at the top few chunks and pick the sentence with the best local match.
    choice = None
    best_local = -1.0
    for candidate in candidates[: min(5, len(candidates))]:
        sentence, local_score = _best_sentence(question, candidate["text"])
        weighted = local_score + 0.6 * candidate["score"]
        if sentence and weighted > best_local:
            best_local = weighted
            choice = (candidate, sentence, local_score)

    if choice is None or choice[2] < 1.0:
        latency_ms = (time.perf_counter() - started) * 1000
        return _not_found(db, protocol, version, question, "no clear matching sentence", latency_ms, actor, extra={"best_lexical": best_lexical})

    candidate, sentence, local_score = choice
    page = int(candidate["page"])
    citation = {
        "page": page,
        "quote": sentence,
        "section": _section_for_page(db, version.id, page),
    }
    answer = f'The protocol states: "{sentence}" (Page {page}).'
    confidence = round(min(0.97, max(0.5, 0.45 + 0.5 * best_lexical + 0.05 * min(local_score, 3.0))), 2)
    latency_ms = (time.perf_counter() - started) * 1000
    record_audit(
        db,
        protocol_id=protocol.id,
        version_id=version.id,
        actor=actor,
        action="answer_served",
        entity_type="protocol_version",
        entity_id=version.id,
        summary=f"Answered a protocol question with a citation from page {page}.",
        details={"question": question, "score": best_score, "lexical_score": candidate["lexical_score"], "vector_score": candidate["vector_score"], "sentence_score": round(local_score, 2)},
        citations=[citation],
        confidence=confidence,
    )
    record_metric(db, stage="rag_answer", latency_ms=latency_ms, protocol_id=protocol.id, version_id=version.id, meta={"found": True})
    return {"answer": answer, "citations": [citation], "confidence": confidence, "found": True, "latency_ms": round(latency_ms, 2)}
