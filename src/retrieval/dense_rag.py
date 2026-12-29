"""DenseRag: standard dense retrieval over the whole law corpus (branch retrieval-dense-rag; replaces the step router
only if it passes the pre-registered test, docs/prereg_dense_rag_16nov.md). Ideas taken from the open-source Convex
RAG component: one search space for everything, paragraphs as chunks, a separate "search text" per chunk, an
optional score threshold, neighbouring chunks, results grouped per document.

  index        every passage of the corpus is embedded once. Its search text is the passage text (arm P) or the
               passage text + newline + its frozen enrichment line (arm E). The text RETURNED is always the
               original passage text.
  per query    cosine similarity with every passage; the best top_k_per_query are kept, then those below
               score_threshold are dropped (no threshold if it is None).
  merge        all queries of a case together; each passage once, with its highest score (ties: passage id).
               The best max_hits are kept.
  neighbours   while the set has fewer than max_passages: for each hit in score order, the passage just before
               and just after it in the same article (corpus order, up to `neighbours` on each side) is added.
               Neighbours count toward max_passages.
  grouping     passages grouped by article; articles ordered by their best hit score, passages inside an article
               in corpus (legal) order. Rank 1..n follows this order.

No model is called here: the embedder is passed in (OpenAIEmbedder, or a fake one in tests).
"""

from dataclasses import dataclass

import numpy as np

from src.rag_v3_steps import article_id_of
from src.retrieval.passage import Passage


@dataclass(frozen=True)
class DenseRagSettings:
    top_k_per_query: int = 4
    score_threshold: float | None = None
    max_hits: int = 20
    max_passages: int = 20
    neighbours: int = 1


def search_text(passage: Passage, enrichment: dict[str, str] | None) -> str:
    """The text that is embedded for a passage: its text, plus its enrichment line in arm E."""
    if enrichment is None:
        return passage.text
    return f"{passage.text}\n{enrichment[passage.id]}"


class DenseRag:
    def __init__(self, passages: list[Passage], embedder, settings: DenseRagSettings,
                 enrichment: dict[str, str] | None = None):
        if enrichment is not None:
            missing = [p.id for p in passages if not enrichment.get(p.id)]
            if missing:
                raise ValueError(f"no enrichment line for {len(missing)} passages, e.g. {missing[:3]}")
        if settings.max_hits > settings.max_passages:
            raise ValueError("max_hits cannot be larger than max_passages")
        self.passages = passages
        self.embedder = embedder
        self.settings = settings
        self.enrichment = enrichment
        self.position = {p.id: i for i, p in enumerate(passages)}
        self.matrix = embedder.embed([search_text(p, enrichment) for p in passages])

    # ---------- steps ----------

    def query_hits(self, query_vector: np.ndarray) -> list[tuple[str, float]]:
        """[(passage id, cosine)] of one query: the best top_k_per_query, then the threshold."""
        scores = self.matrix @ query_vector
        order = sorted(range(len(self.passages)), key=lambda i: (-scores[i], self.passages[i].id))
        hits = [(self.passages[i].id, float(scores[i])) for i in order[:self.settings.top_k_per_query]]
        if self.settings.score_threshold is not None:
            hits = [h for h in hits if h[1] >= self.settings.score_threshold]
        return hits

    @staticmethod
    def merge(per_query: list[list[tuple[str, float]]]) -> list[tuple[str, float]]:
        """Each passage once with its highest score; best first, ties by passage id."""
        best: dict[str, float] = {}
        for hits in per_query:
            for pid, score in hits:
                if pid not in best or score > best[pid]:
                    best[pid] = score
        return sorted(best.items(), key=lambda item: (-item[1], item[0]))

    def neighbours_of(self, passage_id: str) -> list[str]:
        """The passages just before and just after, inside the same article (corpus order): -1, +1, -2, +2, ..."""
        index, article = self.position[passage_id], article_id_of(passage_id)
        found = []
        for distance in range(1, self.settings.neighbours + 1):
            for j in (index - distance, index + distance):
                if 0 <= j < len(self.passages) and article_id_of(self.passages[j].id) == article:
                    found.append(self.passages[j].id)
        return found

    def add_neighbours(self, hit_ids: list[str]) -> list[str]:
        """The neighbour ids added (in order) while the set is smaller than max_passages."""
        chosen, added = set(hit_ids), []
        for pid in hit_ids:
            for neighbour in self.neighbours_of(pid):
                if len(chosen) >= self.settings.max_passages:
                    return added
                if neighbour not in chosen:
                    chosen.add(neighbour)
                    added.append(neighbour)
        return added

    def group(self, hits: list[tuple[str, float]], neighbour_ids: list[str]) -> list[str]:
        """Articles by their best hit score, passages inside an article in corpus order."""
        best_of_article: dict[str, float] = {}
        for pid, score in hits:
            article = article_id_of(pid)
            best_of_article[article] = max(score, best_of_article.get(article, float("-inf")))
        article_rank = {a: r for r, a in enumerate(sorted(best_of_article, key=lambda a: (-best_of_article[a], a)))}
        ids = [pid for pid, _ in hits] + neighbour_ids
        return sorted(ids, key=lambda pid: (article_rank[article_id_of(pid)], self.position[pid]))

    # ---------- one case ----------

    def retrieve(self, queries: list[str]) -> dict:
        """All stages of one case. "passages" is the final set in the frozen layout (rank, passage_id, text) plus
        how each passage got in ("hit" with its score, or "neighbour")."""
        if not queries:
            raise ValueError("no queries")
        query_vectors = self.embedder.embed(queries)
        per_query = [self.query_hits(v) for v in query_vectors]
        merged = self.merge(per_query)
        hits = merged[:self.settings.max_hits]
        neighbour_ids = self.add_neighbours([pid for pid, _ in hits])
        scores = dict(hits)
        text = {p.id: p.text for p in self.passages}
        passages = [{"rank": r, "passage_id": pid, "text": text[pid],
                     "via": "hit" if pid in scores else "neighbour", "score": scores.get(pid)}
                    for r, pid in enumerate(self.group(hits, neighbour_ids), start=1)]
        return {"queries": [{"query": q, "hits": [{"passage_id": pid, "score": s} for pid, s in h]}
                            for q, h in zip(queries, per_query)],
                "merged": [{"passage_id": pid, "score": s} for pid, s in merged],
                "passages": passages}
