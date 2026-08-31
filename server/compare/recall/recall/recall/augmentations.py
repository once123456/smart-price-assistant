from __future__ import annotations

import torchvision.transforms as T
from torchvision.transforms.functional import InterpolationMode

CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)


def tensor_normalize_transform() -> T.Compose:
    return T.Compose(
        [
            T.ToTensor(),
            T.Normalize(mean=CLIP_MEAN, std=CLIP_STD),
        ]
    )


def get_item_transforms(image_size: int) -> T.Compose:
    """Weak augmentation for Item (catalog) images."""
    return T.Compose(
        [
            T.Resize(image_size, interpolation=InterpolationMode.BICUBIC),
            T.CenterCrop(image_size),
            *tensor_normalize_transform().transforms,
        ]
    )


def get_serving_query_transforms(image_size: int) -> T.Compose:
    """Deterministic query preprocessing for online serving (no random aug)."""
    return T.Compose(
        [
            T.Resize(image_size, interpolation=InterpolationMode.BICUBIC),
            T.CenterCrop(image_size),
            *tensor_normalize_transform().transforms,
        ]
    )
