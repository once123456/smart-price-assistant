"""将 OpenCLIP 预训练（webli）下载到 recall artifacts，与 checkpoint 同目录。"""
from __future__ import annotations

from pathlib import Path

from django.core.management.base import BaseCommand

from compare.recall.engine import ensure_recall_on_path, get_recall_artifacts_dir


class Command(BaseCommand):
    help = (
        '下载 open_clip_model.safetensors 到 artifacts/data3_template/，'
        '与 checkpoint_best_val.pt 同级，避免首次 POST /products 在线拉取'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--artifacts-dir',
            type=str,
            default='',
            help='覆盖默认 artifacts/data3_template',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='已存在时仍重新下载并覆盖',
        )

    def handle(self, *args, **options):
        ensure_recall_on_path()
        from recall.pretrained_weights import (
            OPEN_CLIP_WEIGHTS_FILENAME,
            download_open_clip_weights,
        )
        from recall.config import load_manifest

        art = (
            Path(options['artifacts_dir'])
            if options['artifacts_dir']
            else get_recall_artifacts_dir()
        )
        manifest = load_manifest(art / 'manifest.json')
        model_name = manifest.get('backbone', 'ViT-B-16-SigLIP-384')
        tag = manifest.get('pretrained', 'webli')

        target = art / OPEN_CLIP_WEIGHTS_FILENAME
        self.stdout.write(
            f'Download {model_name} / {tag} -> {OPEN_CLIP_WEIGHTS_FILENAME} ...'
        )
        path = download_open_clip_weights(
            art,
            model_name=model_name,
            pretrained_tag=tag,
            force=options['force'],
        )
        mb = path.stat().st_size // (1024 * 1024)
        self.stdout.write(self.style.SUCCESS(f'Done: {OPEN_CLIP_WEIGHTS_FILENAME} ({mb} MB)'))
