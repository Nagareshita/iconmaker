"""Tabler Icon Search — CLI + Python API.

Usage (CLI):
    uv run python .github/skills/tabler-icon-search/scripts/search.py "arrow down" --top-n 10
    uv run python .github/skills/tabler-icon-search/scripts/search.py "ログイン" --variant filled --top-n 5

Output: JSON array of {name, file_path, variant, score, primary_ja}

Python API:
    from scripts.search import search_icons
    results = search_icons("login", top_n=5)
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Literal

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

# ── パス解決 ──────────────────────────────────────────────────────────────────
# このスクリプトは .github/skills/tabler-icon-search/scripts/ に置かれる
_SKILL_DIR = Path(__file__).parent.parent          # .github/skills/tabler-icon-search/
_ROOT      = _SKILL_DIR.parent.parent.parent       # リポジトリルート
_JSONL     = _ROOT / "src" / "icons.jsonl"
_EMB_PATH  = _ROOT / "src" / "icons_embeddings.npz"

# ── データ読み込み（初回のみ） ─────────────────────────────────────────────────
_entries: list[dict] | None = None
_bm25: BM25Okapi | None = None
_embeddings: np.ndarray | None = None
_model: SentenceTransformer | None = None


def _load() -> None:
    global _entries, _bm25, _embeddings, _model
    if _entries is not None:
        return

    _entries = [
        json.loads(line)
        for line in _JSONL.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    tokenized = [e["search"]["bm25_text"].lower().split() for e in _entries]
    _bm25 = BM25Okapi(tokenized)

    npz = np.load(_EMB_PATH, allow_pickle=True)
    _embeddings = npz["embeddings"].astype(np.float32)

    _model = SentenceTransformer("BAAI/bge-m3", local_files_only=True)


def _rrf(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)


def search_icons(
    query: str,
    top_n: int = 10,
    variant: Literal["filled", "outline", "both"] = "both",
    bm25_weight: float = 0.5,
) -> list[dict]:
    """アイコンをハイブリッド検索して上位 N 件を返す。

    Parameters
    ----------
    query       : 検索クエリ（日本語・英語どちらでも可）
    top_n       : 返す件数（デフォルト 10）
    variant     : "filled" / "outline" / "both"
    bm25_weight : 0.0 = セマンティックのみ, 1.0 = BM25 のみ（デフォルト 0.5）

    Returns
    -------
    list of dict: {name, file_path, variant, score, primary_ja}
    """
    _load()

    query = query.strip()
    if not query:
        return []

    bm25_scores = _bm25.get_scores(query.lower().split())
    bm25_rank   = list(np.argsort(bm25_scores)[::-1])

    q_emb      = _model.encode([query], normalize_embeddings=True)[0].astype(np.float32)
    sem_scores = _embeddings @ q_emb
    sem_rank   = list(np.argsort(sem_scores)[::-1])

    bm25_copies = max(1, round(bm25_weight * 10))
    sem_copies  = max(1, round((1 - bm25_weight) * 10))
    fused       = _rrf([bm25_rank] * bm25_copies + [sem_rank] * sem_copies)

    results: list[dict] = []
    for idx, score in fused:
        if len(results) >= top_n:
            break
        entry = _entries[idx]
        fp    = entry["file_path"]
        v     = "filled" if "filled" in fp else "outline"
        if variant != "both" and v != variant:
            continue
        results.append({
            "name":       entry["name"],
            "file_path":  fp,
            "variant":    v,
            "score":      round(float(score), 6),
            "primary_ja": entry["semantics"].get("primary_ja", [])[:3],
        })

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Tabler Icon Search CLI")
    parser.add_argument("query", help="検索クエリ（日本語・英語どちらでも可）")
    parser.add_argument("--top-n",   type=int,   default=10,    help="返す件数 (default: 10)")
    parser.add_argument("--variant", choices=["filled", "outline", "both"], default="both")
    parser.add_argument("--bm25-weight", type=float, default=0.5,
                        help="BM25 の重み 0.0〜1.0 (default: 0.5)")
    args = parser.parse_args()

    t0 = time.time()
    results = search_icons(
        query=args.query,
        top_n=args.top_n,
        variant=args.variant,
        bm25_weight=args.bm25_weight,
    )
    elapsed = time.time() - t0

    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\n# {len(results)} 件 / {elapsed:.2f}s", flush=True)


if __name__ == "__main__":
    main()
