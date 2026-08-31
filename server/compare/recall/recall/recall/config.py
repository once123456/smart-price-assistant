from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

_PKG_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = _PKG_ROOT / "artifacts" / "data3_template"
DEFAULT_CHECKPOINT = ARTIFACTS_DIR / "checkpoint_best_val.pt"
DEFAULT_INDEX_DIR = ARTIFACTS_DIR / "index"
DEFAULT_MANIFEST = ARTIFACTS_DIR / "manifest.json"


@dataclass
class ModelConfig:
    backbone: str = "ViT-B-16-SigLIP-384"
    pretrained: str = "webli"
    embed_dim: int = 512
    share_backbone: bool = False
    freeze_backbone: bool = True
    text_mode: str = "template"
    num_text_fields: int = 5


def load_manifest(path: Path | None = None) -> dict:
    manifest_path = path or DEFAULT_MANIFEST
    with open(manifest_path, encoding="utf-8") as f:
        return json.load(f)
