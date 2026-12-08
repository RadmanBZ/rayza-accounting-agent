"""Retrieval over the accounting knowledge base (markdown in app/knowledge), stored in pgvector."""
import re
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agent.llm import get_provider
from app.models import KnowledgeChunk

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"


def chunk_markdown(text: str) -> list[tuple[str, str]]:
    """Split on level-2 headings; returns (section, body)."""
    parts = re.split(r"^## ", text, flags=re.M)
    out = []
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        body = body.strip()
        if body:
            out.append((head.strip(), body))
    return out


def ingest(db: Session) -> int:
    db.execute(delete(KnowledgeChunk))
    rows: list[KnowledgeChunk] = []
    for f in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = f.read_text()
        title = text.splitlines()[0].lstrip("# ").strip()
        for section, body in chunk_markdown(text):
            rows.append(KnowledgeChunk(source=f.stem, title=title, section=section, content=body))
    vectors = []
    provider = get_provider()
    for i in range(0, len(rows), 32):
        batch = rows[i:i + 32]
        vectors += provider.embed([f"{r.title} — {r.section}\n{r.content}" for r in batch])
    for r, v in zip(rows, vectors, strict=True):
        r.embedding = v
    db.add_all(rows)
    db.flush()
    return len(rows)


def search(db: Session, query: str, k: int = 4) -> list[dict]:
    vec = get_provider().embed([query])[0]
    dist = KnowledgeChunk.embedding.cosine_distance(vec)
    rows = db.execute(select(KnowledgeChunk, dist.label("dist")).order_by(dist).limit(k)).all()
    return [{"source": f"{c.title} › {c.section}", "doc": c.source, "score": round(1 - float(dist_), 3),
             "text": c.content[:900]} for c, dist_ in rows]
