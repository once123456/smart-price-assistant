from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class LambdaMARTConfig:
    model_path: Path
    feature_map_path: Path
