from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np

logger = logging.getLogger(__name__)

AnnBackend = Literal["faiss", "numpy"]


@dataclass
class GalleryIndex:
    """In-memory gallery: numpy brute-force and/or FAISS HNSW."""

    gallery_ids: list[str]
    categories: list[str]
    gallery: np.ndarray | None = None
    faiss_index: object | None = None
    ann_backend: AnnBackend = "numpy"
    hnsw_meta: dict | None = None

    @property
    def size(self) -> int:
        return len(self.gallery_ids)


def build_gallery_matrix(embeddings: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.clip(norms, 1e-8, None)
    return embeddings / norms


def _normalize_queries(query_emb: np.ndarray) -> np.ndarray:
    if query_emb.ndim == 1:
        query_emb = query_emb[np.newaxis, :]
    return query_emb / np.clip(
        np.linalg.norm(query_emb, axis=1, keepdims=True), 1e-8, None
    )


def search_numpy(
    gallery: np.ndarray,
    gallery_ids: list[str],
    query_emb: np.ndarray,
    top_k: int = 10,
) -> list[list[tuple[str, float]]]:
    """Brute-force cosine via normalized dot product."""
    q = _normalize_queries(query_emb)
    scores = q @ gallery.T
    results: list[list[tuple[str, float]]] = []
    for row in scores:
        idx = np.argsort(-row)[:top_k]
        results.append([(gallery_ids[i], float(row[i])) for i in idx])
    return results


def build_hnsw_index(
    gallery: np.ndarray,
    *,
    m: int = 32,
    ef_construction: int = 200,
) -> object:
    import faiss

    dim = gallery.shape[1]
    index = faiss.IndexHNSWFlat(dim, m, faiss.METRIC_INNER_PRODUCT)
    index.hnsw.efConstruction = ef_construction
    index.add(gallery.astype(np.float32))
    return index


def save_hnsw_index(
    index: object,
    path: Path,
    *,
    meta: dict | None = None,
) -> None:
    import faiss

    path.parent.mkdir(parents=True, exist_ok=True)
    # Python binary I/O avoids faiss C++ path issues on Windows (non-ASCII paths).
    blob = faiss.serialize_index(index)
    with open(path, "wb") as f:
        f.write(blob)
    if meta is not None:
        meta_path = path.with_name("hnsw_meta.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)


def load_hnsw_index(path: Path) -> tuple[object, dict | None]:
    import faiss

    with open(path, "rb") as f:
        # faiss.deserialize_index expects uint8 ndarray, not raw bytes
        blob = np.frombuffer(f.read(), dtype=np.uint8)
        index = faiss.deserialize_index(blob)
    meta_path = path.with_name("hnsw_meta.json")
    meta = None
    if meta_path.is_file():
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    return index, meta


def search_faiss(
    index: object,
    gallery_ids: list[str],
    query_emb: np.ndarray,
    top_k: int = 10,
    *,
    ef_search: int = 64,
) -> list[list[tuple[str, float]]]:
    import faiss

    q = _normalize_queries(query_emb).astype(np.float32)
    if hasattr(index, "hnsw"):
        index.hnsw.efSearch = ef_search
    k = min(top_k, len(gallery_ids))
    if k <= 0:
        return [[]]
    scores, indices = index.search(q, k)
    results: list[list[tuple[str, float]]] = []
    for row_scores, row_idx in zip(scores, indices, strict=True):
        hits: list[tuple[str, float]] = []
        for score, idx in zip(row_scores, row_idx, strict=True):
            if idx < 0:
                continue
            hits.append((gallery_ids[int(idx)], float(score)))
        results.append(hits)
    return results


def search(
    gallery_index: GalleryIndex | np.ndarray,
    gallery_ids: list[str],
    query_emb: np.ndarray,
    top_k: int = 10,
    *,
    ef_search: int = 64,
) -> list[list[tuple[str, float]]]:
    """Unified search: GalleryIndex (faiss/numpy) or legacy ndarray gallery."""
    if isinstance(gallery_index, GalleryIndex):
        if gallery_index.ann_backend == "faiss" and gallery_index.faiss_index is not None:
            return search_faiss(
                gallery_index.faiss_index,
                gallery_index.gallery_ids,
                query_emb,
                top_k,
                ef_search=ef_search,
            )
        if gallery_index.gallery is not None:
            return search_numpy(
                gallery_index.gallery,
                gallery_index.gallery_ids,
                query_emb,
                top_k,
            )
        raise RuntimeError("GalleryIndex has no searchable backend")

    return search_numpy(gallery_index, gallery_ids, query_emb, top_k)


def load_index(
    index_dir: Path,
    *,
    ann_backend: AnnBackend = "faiss",
    hnsw_path: str = "hnsw.faiss",
    ef_search: int = 64,
) -> GalleryIndex:
    """Load gallery ids; prefer FAISS HNSW when available (skip gallery.npy)."""
    with open(index_dir / "sku_ids.json", encoding="utf-8") as f:
        ids = json.load(f)
    with open(index_dir / "categories.json", encoding="utf-8") as f:
        cats = json.load(f)

    hnsw_file = index_dir / hnsw_path
    faiss_index = None
    hnsw_meta = None
    backend: AnnBackend = "numpy"
    gallery: np.ndarray | None = None

    if ann_backend == "faiss" and hnsw_file.is_file():
        try:
            faiss_index, hnsw_meta = load_hnsw_index(hnsw_file)
            backend = "faiss"
        except Exception as exc:
            logger.warning("FAISS index load failed, fallback to numpy: %s", exc)
    elif ann_backend == "faiss" and not hnsw_file.is_file():
        logger.warning(
            "FAISS backend requested but %s missing; using numpy brute-force",
            hnsw_file,
        )

    if backend == "numpy":
        emb = np.load(index_dir / "gallery.npy")
        gallery = build_gallery_matrix(emb)

    _ = ef_search  # used at search time by caller
    return GalleryIndex(
        gallery_ids=ids,
        categories=cats,
        gallery=gallery if backend == "numpy" else None,
        faiss_index=faiss_index,
        ann_backend=backend,
        hnsw_meta=hnsw_meta,
    )
