from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal

from PIL import Image

SubjectMode = Literal['rembg', 'none']
StageName = Literal['rembg', 'denoise']


@dataclass
class ProcessResult:
    image: Image.Image
    stages_applied: List[StageName] = field(default_factory=list)
    artifacts: Dict[str, Path] = field(default_factory=dict)
