"""Exploration of dense RAG on the 8 DEV variants only (before the pre-registration is frozen). Calls the OpenAI
embedding API (text-embedding-3-large) for texts that are not cached yet: run it only on a "REAL RUN" instruction.

It never opens a test item (FV1-FV8, FB.., FC..) or a held-out variant: only ids in config.yaml
dense_rag.explore_ids are accepted. Settings default to config.yaml dense_rag; each one can be changed on the command
line for exploration. Nothing here is a test result; the numbers only help choose the settings that the
pre-registration then fixes.

Two modes:
  dev cases   for each dev variant: the queries (baseline S1 steps, or the description), the per-query hits, the final
              set, and the rank of the variant's target (accepted_target_ids, else target_passage_id).
  --ask TEXT  one free query: the best --top-k passages with their scores (to look at how the corpus answers).

Written to dense_rag.explore_output_dir/<UTC time>/: settings.json, <id>.json per variant, report.txt, usage.jsonl
(one line per API request: tokens, seconds). Vectors are cached in dense_rag.cache_dir (never recomputed).

The key OPENAI_API_KEY is taken from the environment, or from the project's .env file (paths.env_file, loaded as
the other API clients do); it is never printed.

Run from the project root:
    .venv\\Scripts\\python.exe -m scripts.dense_rag_explore [--query-mode quote|fields|description] [--top-k 4]
        [--max-hits 20] [--max-passages 20] [--neighbours 1] [--threshold 0.3] [--ids 01.1,06.1]
    .venv\\Scripts\\python.exe -m scripts.dense_rag_explore --ask "the customer may cancel the order" [--top-k 10]
"""

import argparse
import json
import sys
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from scripts.fvb_eval import dev_targets
from src.config import load_config, project_path
from src.rag_v3_steps import article_id_of
from src.retrieval.baseline_steps import QUERY_MODES, case_queries, check_folder, load_steps
from src.retrieval.dense_rag import DenseRag, DenseRagSettings
from src.retrieval.embedding_cache import EmbeddingCache
from src.retrieval.passage import load_passages


def settings_from(config: dict, args=None) -> tuple[DenseRagSettings, str]:
    """(settings, query mode) from config.yaml dense_rag, with command-line overrides."""
    section = config["dense_rag"]
    settings = DenseRagSettings(top_k_per_query=section["top_k_per_query"], score_threshold=section["score_threshold"],
                                max_hits=section["max_hits"], max_passages=section["max_passages"],
                                neighbours=section["neighbours"])
    mode = section["query_mode"]
    if args is not None:
        overrides = {"top_k_per_query": args.top_k, "score_threshold": args.threshold, "max_hits": args.max_hits,
                     "max_passages": args.max_passages, "neighbours": args.neighbours}
        settings = replace(settings, **{k: v for k, v in overrides.items() if v is not None})
        mode = args.query_mode or mode
    return settings, mode


def check_ids(config: dict, ids: list[str]) -> None:
    allowed = config["dense_rag"]["explore_ids"]
    refused = [i for i in ids if i not in allowed]
    if refused:
        raise ValueError(f"only the dev variants {allowed} may be explored; refused: {refused}")


def target_rank(passages: list[dict], targets: list[str]) -> int | None:
    ranks = [p["rank"] for p in passages if p["passage_id"] in targets]
    return min(ranks) if ranks else None


def explore_case(rag: DenseRag, queries: list[str], targets: list[str]) -> dict:
    result = rag.retrieve(queries)
    merged_ids = [m["passage_id"] for m in result["merged"]]
    target_articles = {article_id_of(t) for t in targets}
    result["target"] = {
        "ids": targets,
        "final_rank": target_rank(result["passages"], targets),
        "merged_position": min((merged_ids.index(t) + 1 for t in targets if t in merged_ids), default=None),
        "article_in_final_set": bool(target_articles & {article_id_of(p["passage_id"]) for p in result["passages"]}),
    }
    return result


def case_line(case_id: str, n_queries: int, result: dict) -> str:
    t = result["target"]
    articles = list(dict.fromkeys(article_id_of(p["passage_id"]) for p in result["passages"]))
    n_neighbours = sum(p["via"] == "neighbour" for p in result["passages"])
    return (f"{case_id:<6} queries {n_queries:<3} passages {len(result['passages']):<3} (neighbours {n_neighbours}) "
            f"target {','.join(t['ids'])}: final rank {t['final_rank'] or 'no'}, merged position "
            f"{t['merged_position'] or 'not hit'}, article in set {'yes' if t['article_in_final_set'] else 'no'}\n"
            f"       articles: {' '.join(articles)}")


def run_dev(config: dict, ids: list[str], rag: DenseRag, mode: str, out_dir: Path) -> str:
    """Explore the dev variants; write <id>.json and report.txt into out_dir; return the report text."""
    step_folder = config["dense_rag"]["step_folders"]["dev"]
    folder = project_path(step_folder["folder"])
    check_folder(folder, step_folder["sha256"])
    targets = dev_targets(config)
    cases_dir = project_path(config["paths"]["cases"])
    lines, found = [], 0
    for case_id in ids:
        description = (cases_dir / case_id / config["paths"]["case_description_file"]).read_text(encoding="utf-8")
        steps = None if mode == "description" else load_steps(folder, case_id)
        queries = case_queries(mode, description, steps)
        result = explore_case(rag, queries, targets[case_id])
        (out_dir / f"{case_id}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
        found += result["target"]["final_rank"] is not None
        lines.append(case_line(case_id, len(queries), result))
    lines.append(f"\ndev targets in the final set: {found}/{len(ids)}")
    report = "\n".join(lines)
    (out_dir / "report.txt").write_text(report + "\n", encoding="utf-8")
    return report


def ask(rag: DenseRag, text: str, top_k: int) -> str:
    vector = rag.embedder.embed([text])[0]
    scores = rag.matrix @ vector
    order = sorted(range(len(rag.passages)), key=lambda i: (-scores[i], rag.passages[i].id))[:top_k]
    lines = [f"query: {text}"]
    for r, i in enumerate(order, start=1):
        p = rag.passages[i]
        body = " ".join(p.text.split("\n", 1)[-1].split())
        lines.append(f"{r:>2}. {scores[i]:.3f} {p.id:<16} {p.title} | {body[:140]}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    from src.retrieval.openai_embedder import OpenAIEmbedder

    parser = argparse.ArgumentParser(description="Dense RAG exploration on the dev variants (calls the OpenAI API).")
    parser.add_argument("--ids", help="comma-separated dev variant ids (default: all of dense_rag.explore_ids)")
    parser.add_argument("--query-mode", choices=QUERY_MODES)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--max-hits", type=int)
    parser.add_argument("--max-passages", type=int)
    parser.add_argument("--neighbours", type=int)
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--ask", help="one free query instead of the dev variants")
    args = parser.parse_args(argv)
    config = load_config()
    section = config["dense_rag"]
    try:
        settings, mode = settings_from(config, args)
        ids = [i.strip() for i in args.ids.split(",")] if args.ids else list(section["explore_ids"])
        check_ids(config, ids)
        if section["enrichment_file"]:
            raise ValueError("arm E (enrichment_file) is not built yet; set it to null")
    except ValueError as e:
        sys.exit(f"Not started: {e}")
    load_dotenv(project_path(config["paths"]["env_file"]))   # puts OPENAI_API_KEY into the environment (never printed)
    out_dir = project_path(section["explore_output_dir"]) / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    model = section["embedding_model"]
    cache_file = project_path(section["cache_dir"]) / f"{model}_{section['dimensions'] or 'full'}.jsonl"
    try:
        embedder = OpenAIEmbedder(model, EmbeddingCache(cache_file, model), section["batch_size"],
                                  section["dimensions"], usage_log=out_dir / "usage.jsonl")
    except RuntimeError as e:
        sys.exit(f"Not started: {e}")
    out_dir.mkdir(parents=True)
    passages = load_passages(project_path(config["study2_corpus"]["passages"]))
    (out_dir / "settings.json").write_text(json.dumps(
        {"model": model, "dimensions": section["dimensions"], "query_mode": mode, "settings": asdict(settings),
         "ids": ids, "ask": args.ask, "cache_file": str(cache_file)}, indent=2) + "\n", encoding="utf-8")
    rag = DenseRag(passages, embedder, settings)
    report = ask(rag, args.ask, args.top_k or 10) if args.ask else run_dev(config, ids, rag, mode, out_dir)
    if args.ask:
        (out_dir / "report.txt").write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\nAPI: {embedder.api_texts} texts, {embedder.api_tokens} tokens (cached texts cost nothing). "
          f"Written to {out_dir}")


if __name__ == "__main__":
    main()
