"""FAISS HNSW 与 numpy 暴力检索一致性单测。"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_SERVER = os.path.join(os.path.dirname(__file__), '..', '..', '..')
_RECALL_PKG = os.path.join(os.path.dirname(__file__), '..', 'recall')
sys.path.insert(0, _SERVER)
sys.path.insert(0, _RECALL_PKG)

from recall.retrieval import (  # noqa: E402
    build_gallery_matrix,
    build_hnsw_index,
    load_index,
    save_hnsw_index,
    search_faiss,
    search_numpy,
)


class TestRetrievalAnn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import faiss  # noqa: F401
        except ImportError:
            raise unittest.SkipTest('faiss-cpu not installed')

        rng = np.random.default_rng(42)
        raw = rng.standard_normal((128, 32)).astype(np.float32)
        cls.gallery = build_gallery_matrix(raw)
        cls.ids = [f'spu_{i}' for i in range(cls.gallery.shape[0])]
        cls.index = build_hnsw_index(cls.gallery, m=16, ef_construction=64)
        cls.query = build_gallery_matrix(rng.standard_normal((1, 32)).astype(np.float32))

    def test_faiss_matches_numpy_top20(self):
        np_hits = search_numpy(self.gallery, self.ids, self.query, top_k=20)[0]
        fa_hits = search_faiss(
            self.index, self.ids, self.query, top_k=20, ef_search=64,
        )[0]
        np_ids = [h[0] for h in np_hits]
        fa_ids = [h[0] for h in fa_hits]
        self.assertEqual(np_ids, fa_ids)
        for (_, np_s), (_, fa_s) in zip(np_hits[:5], fa_hits[:5], strict=True):
            self.assertAlmostEqual(np_s, fa_s, places=4)

    def test_load_index_skips_gallery_npy_when_faiss_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            index_dir = Path(tmp)
            ids = [f'spu_{i}' for i in range(self.gallery.shape[0])]
            cats = ['cat'] * len(ids)
            (index_dir / 'sku_ids.json').write_text(
                json.dumps(ids), encoding='utf-8',
            )
            (index_dir / 'categories.json').write_text(
                json.dumps(cats), encoding='utf-8',
            )
            save_hnsw_index(self.index, index_dir / 'hnsw.faiss')
            with mock.patch('recall.retrieval.np.load') as mock_load:
                gi = load_index(index_dir, ann_backend='faiss')
            mock_load.assert_not_called()
            self.assertEqual(gi.ann_backend, 'faiss')
            self.assertIsNone(gi.gallery)


if __name__ == '__main__':
    unittest.main()
