from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

import torch
from PIL import Image

from recall.augmentations import get_serving_query_transforms
from recall.config import (
    ARTIFACTS_DIR,
    DEFAULT_CHECKPOINT,
    DEFAULT_INDEX_DIR,
    DEFAULT_MANIFEST,
    load_manifest,
)
from recall.model import build_asymmetric_dual_tower
from recall.pretrained_weights import resolve_open_clip_pretrained
from recall.retrieval import GalleryIndex, search
from recall.retrieval import load_index as _load_index
from recall.text_template import format_product_text

VlmStatus = Literal["ok", "partial", "timeout", "fail"]
AnnBackend = Literal["faiss", "numpy"]


class RecallService:
    """Load data3 template checkpoint + gallery index; run Query -> TopK retrieval."""

    def __init__(
        self,
        checkpoint: str | Path | None = None,
        index_dir: str | Path | None = None,
        manifest_path: str | Path | None = None,
        device: str | None = None,
        max_desc_chars: int | None = None,
        ann_backend: AnnBackend = "faiss",
        hnsw_ef_search: int = 64,
    ) -> None:
        manifest = load_manifest(Path(manifest_path) if manifest_path else DEFAULT_MANIFEST)
        self.emb_version = manifest.get("emb_version", "data3_template_best_val")
        self.text_mode = manifest.get("text_mode", "template")
        self.max_desc_chars = max_desc_chars or int(manifest.get("max_desc_chars", 200))
        pretrained = manifest.get("pretrained", "webli")
        manifest_ann = manifest.get("ann_backend", ann_backend)
        if manifest_ann in ("faiss", "hnsw"):
            ann_backend = "faiss"
        elif manifest_ann == "numpy":
            ann_backend = "numpy"

        ckpt_path = Path(checkpoint or DEFAULT_CHECKPOINT)
        index_path = Path(index_dir or DEFAULT_INDEX_DIR)
        if not ckpt_path.is_file():
            raise FileNotFoundError(
                f"Checkpoint not found: {ckpt_path}. "
                f"Copy from outputs/formal_run_data3_template/ — see docs/RECALL_VECTOR.md"
            )
        if not (index_path / "gallery.npy").is_file():
            raise FileNotFoundError(
                f"Gallery index not found: {index_path / 'gallery.npy'}. "
                f"See docs/RECALL_VECTOR.md"
            )

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = torch.device(device)

        ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        model_cfg = ckpt.get("config", {}).get("model", {})
        if isinstance(model_cfg, dict):
            self.text_mode = model_cfg.get("text_mode", self.text_mode)
        else:
            model_cfg = {
                "backbone": manifest.get("backbone", "ViT-B-16-SigLIP-384"),
                "embed_dim": manifest.get("embed_dim", 512),
                "text_mode": self.text_mode,
                "share_backbone": False,
                "freeze_backbone": True,
                "num_text_fields": 5,
            }

        backbone = model_cfg.get("backbone", manifest.get("backbone", "ViT-B-16-SigLIP-384"))
        pretrained_resolved = resolve_open_clip_pretrained(
            ckpt_path.parent, pretrained, model_name=backbone
        )
        self.model = build_asymmetric_dual_tower(model_cfg, pretrained=pretrained_resolved)
        self.model.load_state_dict(ckpt["model_state_dict"])
        self.model.to(self.device).eval()

        self.gallery_index: GalleryIndex = _load_index(
            index_path,
            ann_backend=ann_backend,
        )
        self.spu_ids = self.gallery_index.gallery_ids
        self.categories = self.gallery_index.categories
        self._category_by_spu = dict(zip(self.spu_ids, self.categories, strict=True))
        self.ann_backend = self.gallery_index.ann_backend
        self.hnsw_ef_search = hnsw_ef_search
        self._transform = get_serving_query_transforms(self.model.image_size)

    def _preprocess(self, image: Image.Image) -> torch.Tensor:
        if image.mode != "RGB":
            image = image.convert("RGB")
        tensor = self._transform(image).unsqueeze(0)
        return tensor.to(self.device)

    @torch.no_grad()
    def _encode_query(
        self,
        image_tensor: torch.Tensor,
        *,
        title: str = "",
        brand: str = "",
        category: str = "",
        description: str = "",
        is_secondhand: bool | None = None,
        image_only: bool = False,
    ) -> tuple[torch.Tensor, str]:
        if image_only or self.text_mode != "template":
            if self.text_mode != "template" and not image_only:
                raise NotImplementedError(
                    f"recall package default is template mode; got text_mode={self.text_mode!r}"
                )
            out = self.model.encode_query(image_tensor, image_only=True)
            return out.embedding, "image_only"

        text = format_product_text(
            category=category,
            brand=brand,
            title=title,
            description=description,
            is_secondhand=is_secondhand,
            max_desc_chars=self.max_desc_chars,
        )
        fused, _ = self.model.encode_query_dual(image_tensor, texts=[text])
        return fused.embedding, "image_text"

    @torch.no_grad()
    def retrieve(
        self,
        image: Image.Image,
        *,
        title: str = "",
        brand: str = "",
        category: str = "",
        description: str = "",
        is_secondhand: bool | None = None,
        top_k: int = 50,
        image_only: bool = False,
        vlm_status: VlmStatus = "ok",
    ) -> dict[str, Any]:
        """
        Run Query encoding and gallery Top-K search (SPU-level ids).

        Returns dict with keys: candidates, meta.
        """
        use_image_only = image_only or vlm_status in ("timeout", "fail")
        if vlm_status == "partial" and not any([title, brand, category, description]):
            use_image_only = True

        tensor = self._preprocess(image)
        t_encode = time.perf_counter()
        emb, query_mode = self._encode_query(
            tensor,
            title=title,
            brand=brand,
            category=category,
            description=description,
            is_secondhand=is_secondhand,
            image_only=use_image_only,
        )
        encode_ms = (time.perf_counter() - t_encode) * 1000
        q = emb.cpu().numpy()
        t_ann = time.perf_counter()
        hits = search(
            self.gallery_index,
            self.spu_ids,
            q,
            top_k=top_k,
            ef_search=self.hnsw_ef_search,
        )[0]
        ann_ms = (time.perf_counter() - t_ann) * 1000

        candidates = []
        for rank, (spu_id, score) in enumerate(hits, start=1):
            candidates.append(
                {
                    "spu_id": spu_id,
                    "sku_id": spu_id,  # legacy alias (Gallery sku_ids.json = SPU ids)
                    "score": score,
                    "rank": rank,
                    "category": self._category_by_spu.get(spu_id, ""),
                }
            )

        return {
            "candidates": candidates,
            "meta": {
                "emb_version": self.emb_version,
                "text_mode": self.text_mode,
                "query_mode": query_mode,
                "vlm_status": vlm_status,
                "gallery_size": len(self.spu_ids),
                "ann_backend": self.ann_backend,
                "latency_ms": {
                    "encode_ms": round(encode_ms, 2),
                    "ann_ms": round(ann_ms, 2),
                    "encode_and_search": round(encode_ms + ann_ms, 2),
                },
            },
        }
