from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import open_clip
import torch
import torch.nn as nn
import torch.nn.functional as F

from recall.text_template import NUM_TEXT_FIELDS


TowerName = Literal["query", "item"]
TextMode = Literal["template", "field_fusion"]


def _resolve_image_size(clip_model: nn.Module) -> int:
    visual = clip_model.visual
    size = getattr(visual, "image_size", None)
    if size is None:
        cfg = getattr(visual, "patch_embed", None)
        if cfg is not None and hasattr(cfg, "img_size"):
            size = cfg.img_size
    if isinstance(size, (list, tuple)):
        size = size[0]
    if size is None:
        size = 224
    return int(size)


@dataclass
class TowerOutput:
    embedding: torch.Tensor
    image_embedding: torch.Tensor
    text_embedding: torch.Tensor | None


class FusionHead(nn.Module):
    """Late fusion: learnable gate between image and text embeddings."""

    def __init__(self, dim: int, out_dim: int) -> None:
        super().__init__()
        self.gate = nn.Parameter(torch.tensor(0.7))
        self.proj = nn.Sequential(
            nn.Linear(dim, out_dim),
            nn.GELU(),
            nn.Linear(out_dim, out_dim),
        )

    def forward(
        self,
        image_emb: torch.Tensor,
        text_emb: torch.Tensor | None,
        *,
        image_only: bool = False,
    ) -> torch.Tensor:
        image_emb = F.normalize(image_emb, dim=-1)
        if text_emb is None or image_only:
            return F.normalize(self.proj(image_emb), dim=-1)
        text_emb = F.normalize(text_emb, dim=-1)
        w = torch.sigmoid(self.gate)
        fused = w * image_emb + (1.0 - w) * text_emb
        return F.normalize(self.proj(fused), dim=-1)


class FieldFusionHead(nn.Module):
    """Fuse per-field text embeddings into one vector (field_fusion mode)."""

    def __init__(self, dim: int, num_fields: int = NUM_TEXT_FIELDS) -> None:
        super().__init__()
        self.num_fields = num_fields
        self.gates = nn.Parameter(torch.zeros(num_fields))
        self.proj = nn.Sequential(
            nn.Linear(dim, dim),
            nn.GELU(),
            nn.Linear(dim, dim),
        )

    def forward(
        self,
        field_emb: torch.Tensor,
        field_mask: torch.Tensor,
    ) -> torch.Tensor:
        normed = F.normalize(field_emb, dim=-1)
        w = F.softmax(self.gates, dim=0).unsqueeze(0).expand(field_emb.size(0), -1)
        mask_f = field_mask.float()
        w = w * mask_f
        all_masked = mask_f.sum(dim=1) == 0
        if all_masked.any():
            uniform = torch.full_like(w, 1.0 / self.num_fields)
            w = torch.where(all_masked.unsqueeze(1), uniform, w)
        w = w / w.sum(dim=1, keepdim=True).clamp(min=1e-6)
        fused = (normed * w.unsqueeze(-1)).sum(dim=1)
        return F.normalize(self.proj(fused), dim=-1)


class ProductTower(nn.Module):
    """Single tower: OpenCLIP image + text encoders with fusion."""

    def __init__(
        self,
        model_name: str,
        pretrained: str,
        embed_dim: int = 512,
        freeze_backbone: bool = True,
        text_mode: TextMode = "template",
        num_text_fields: int = NUM_TEXT_FIELDS,
    ) -> None:
        super().__init__()
        self.text_mode = text_mode
        self.num_text_fields = num_text_fields
        clip_model, _, _ = open_clip.create_model_and_transforms(
            model_name,
            pretrained=pretrained,
        )
        self.clip = clip_model
        self.freeze_backbone = freeze_backbone
        if freeze_backbone:
            for p in self.clip.parameters():
                p.requires_grad = False
        self.tokenizer = open_clip.get_tokenizer(model_name)
        self.image_size = _resolve_image_size(clip_model)

        with torch.no_grad():
            device = next(clip_model.parameters()).device
            dummy = torch.zeros(1, 3, self.image_size, self.image_size, device=device)
            img_dim = int(clip_model.encode_image(dummy).shape[-1])
            tokens = self.tokenizer(["test"]).to(device)
            txt_dim = int(clip_model.encode_text(tokens).shape[-1])

        self.img_proj = nn.Linear(img_dim, embed_dim) if img_dim != embed_dim else nn.Identity()
        self.txt_proj = nn.Linear(txt_dim, embed_dim) if txt_dim != embed_dim else nn.Identity()
        self.fusion = FusionHead(embed_dim, embed_dim)
        self.field_fusion = (
            FieldFusionHead(embed_dim, num_text_fields)
            if text_mode == "field_fusion"
            else None
        )
        self.embed_dim = embed_dim

    def encode_image(self, images: torch.Tensor) -> torch.Tensor:
        if self.freeze_backbone:
            with torch.no_grad():
                return self.clip.encode_image(images)
        return self.clip.encode_image(images)

    def encode_text(self, texts: list[str]) -> torch.Tensor:
        tokens = self.tokenizer(texts).to(next(self.parameters()).device)
        if self.freeze_backbone:
            with torch.no_grad():
                return self.clip.encode_text(tokens)
        return self.clip.encode_text(tokens)

    def encode_field_texts(
        self,
        field_texts: list[list[str]],
        field_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        if self.field_fusion is None:
            raise RuntimeError("encode_field_texts requires text_mode='field_fusion'")
        b = len(field_texts)
        flat = [s for row in field_texts for s in row]
        emb = self.txt_proj(self.encode_text(flat)).view(b, self.num_text_fields, -1)
        device = emb.device
        if field_mask is None:
            mask = torch.ones(b, self.num_text_fields, dtype=torch.bool, device=device)
        else:
            mask = field_mask.to(device=device, dtype=torch.bool)
        return self.field_fusion(emb, mask)

    def _encode_text_side(
        self,
        texts: list[str] | None = None,
        field_texts: list[list[str]] | None = None,
        field_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        if self.text_mode == "template":
            if texts is None:
                raise ValueError("texts required for text_mode='template'")
            return self.txt_proj(self.encode_text(texts))
        if field_texts is None:
            raise ValueError("field_texts required for text_mode='field_fusion'")
        return self.encode_field_texts(field_texts, field_mask)

    def forward(
        self,
        images: torch.Tensor,
        texts: list[str] | None = None,
        field_texts: list[list[str]] | None = None,
        field_mask: torch.Tensor | None = None,
        *,
        image_only: bool = False,
    ) -> TowerOutput:
        img_emb = self.img_proj(self.encode_image(images))
        txt_emb = None
        if not image_only and (texts is not None or field_texts is not None):
            txt_emb = self._encode_text_side(texts, field_texts, field_mask)
        emb = self.fusion(img_emb, txt_emb, image_only=image_only)
        return TowerOutput(
            embedding=emb,
            image_embedding=F.normalize(img_emb, dim=-1),
            text_embedding=None if txt_emb is None else F.normalize(txt_emb, dim=-1),
        )

    def forward_query_dual(
        self,
        images: torch.Tensor,
        texts: list[str] | None = None,
        field_texts: list[list[str]] | None = None,
        field_mask: torch.Tensor | None = None,
    ) -> tuple[TowerOutput, TowerOutput]:
        img_emb = self.img_proj(self.encode_image(images))
        norm_img = F.normalize(img_emb, dim=-1)
        img_only_emb = self.fusion(img_emb, None, image_only=True)
        txt_emb = self._encode_text_side(texts, field_texts, field_mask)
        norm_txt = F.normalize(txt_emb, dim=-1)
        fused_emb = self.fusion(img_emb, txt_emb, image_only=False)
        return (
            TowerOutput(
                embedding=fused_emb,
                image_embedding=norm_img,
                text_embedding=norm_txt,
            ),
            TowerOutput(
                embedding=img_only_emb,
                image_embedding=norm_img,
                text_embedding=None,
            ),
        )


class AsymmetricDualTower(nn.Module):
    """Query tower + Item tower for product retrieval."""

    def __init__(
        self,
        model_name: str,
        pretrained: str,
        embed_dim: int = 512,
        share_backbone: bool = False,
        freeze_backbone: bool = True,
        text_mode: TextMode = "template",
        num_text_fields: int = NUM_TEXT_FIELDS,
    ) -> None:
        super().__init__()
        self.text_mode = text_mode
        tower_kw = dict(
            embed_dim=embed_dim,
            freeze_backbone=freeze_backbone,
            text_mode=text_mode,
            num_text_fields=num_text_fields,
        )
        self.query_tower = ProductTower(model_name, pretrained, **tower_kw)
        if share_backbone:
            self.item_tower = self.query_tower
        else:
            self.item_tower = ProductTower(model_name, pretrained, **tower_kw)
        self.freeze_backbone = freeze_backbone
        self.share_backbone = share_backbone
        self.embed_dim = embed_dim
        self.image_size = self.query_tower.image_size

    def encode_query(
        self,
        images: torch.Tensor,
        texts: list[str] | None = None,
        field_texts: list[list[str]] | None = None,
        field_mask: torch.Tensor | None = None,
        *,
        image_only: bool = False,
    ) -> TowerOutput:
        return self.query_tower(
            images,
            texts,
            field_texts,
            field_mask,
            image_only=image_only,
        )

    def encode_query_dual(
        self,
        images: torch.Tensor,
        texts: list[str] | None = None,
        field_texts: list[list[str]] | None = None,
        field_mask: torch.Tensor | None = None,
    ) -> tuple[TowerOutput, TowerOutput]:
        return self.query_tower.forward_query_dual(
            images, texts, field_texts, field_mask
        )


def build_asymmetric_dual_tower(
    model_cfg: dict,
    *,
    pretrained: str,
) -> AsymmetricDualTower:
    """Construct tower from checkpoint model config dict."""
    return AsymmetricDualTower(
        model_name=model_cfg.get("backbone", "ViT-B-16-SigLIP-384"),
        pretrained=pretrained,
        embed_dim=int(model_cfg.get("embed_dim", 512)),
        share_backbone=bool(model_cfg.get("share_backbone", False)),
        freeze_backbone=bool(model_cfg.get("freeze_backbone", True)),
        text_mode=model_cfg.get("text_mode", "template"),
        num_text_fields=int(model_cfg.get("num_text_fields", NUM_TEXT_FIELDS)),
    )
