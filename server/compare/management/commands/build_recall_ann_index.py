"""从 gallery.npy 构建 FAISS HNSW 索引（index/hnsw.faiss）。"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from django.core.management.base import BaseCommand

from compare.recall.engine import get_recall_artifacts_dir


class Command(BaseCommand):
    help = '从 Gallery gallery.npy 构建 FAISS HNSW 索引 (hnsw.faiss)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--artifacts-dir',
            type=str,
            default='',
            help='覆盖默认 artifacts/data3_template 目录',
        )
        parser.add_argument('--m', type=int, default=32, help='HNSW M 参数')
        parser.add_argument(
            '--ef-construction',
            type=int,
            default=200,
            help='HNSW efConstruction',
        )
        parser.add_argument(
            '--ef-search',
            type=int,
            default=64,
            help='写入 hnsw_meta.json 的默认 efSearch',
        )

    def handle(self, *args, **options):
        from compare.recall.engine import ensure_recall_on_path

        ensure_recall_on_path()
        try:
            from recall.retrieval import build_gallery_matrix, build_hnsw_index, save_hnsw_index
        except ImportError as exc:
            self.stderr.write(
                self.style.ERROR(
                    '缺少 faiss 或 recall 包，请: pip install -r requirements.txt'
                )
            )
            raise SystemExit(1) from exc

        art = (
            Path(options['artifacts_dir'])
            if options['artifacts_dir']
            else get_recall_artifacts_dir()
        )
        index_dir = art / 'index'
        gallery_path = index_dir / 'gallery.npy'
        if not gallery_path.is_file():
            self.stderr.write(self.style.ERROR(f'缺少 {gallery_path}'))
            raise SystemExit(1)

        emb = np.load(gallery_path)
        gallery = build_gallery_matrix(emb)
        m = options['m']
        ef_construction = options['ef_construction']
        ef_search = options['ef_search']

        self.stdout.write(
            f'Building HNSW: N={gallery.shape[0]}, D={gallery.shape[1]}, M={m}, '
            f'efConstruction={ef_construction}'
        )
        index = build_hnsw_index(gallery, m=m, ef_construction=ef_construction)
        out_path = index_dir / 'hnsw.faiss'
        meta = {
            'ann_backend': 'hnsw',
            'm': m,
            'ef_construction': ef_construction,
            'ef_search': ef_search,
            'metric': 'inner_product',
            'gallery_rows': int(gallery.shape[0]),
            'embed_dim': int(gallery.shape[1]),
        }
        save_hnsw_index(index, out_path, meta=meta)

        manifest_path = art / 'manifest.json'
        if manifest_path.is_file():
            with open(manifest_path, encoding='utf-8') as f:
                manifest = json.load(f)
        else:
            manifest = {}
        manifest['ann_backend'] = 'hnsw'
        manifest['hnsw_m'] = m
        manifest['hnsw_ef_search'] = ef_search
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
            f.write('\n')

        self.stdout.write(self.style.SUCCESS(f'Wrote index/hnsw.faiss ({gallery.shape[0]} vectors)'))
