"""类目规则模糊召回单测。"""
import unittest

from compare.recall.product_categories import (
    classify,
    collect_category_rule_keywords,
)
from compare.recall.tests.test_multi_path import RecallHit


class TestProductCategories(unittest.TestCase):
    def test_classify_backpack(self):
        self.assertEqual(classify('GMT儿童护脊书包双肩包'), '书包/背包')

    def test_classify_bare_earphone(self):
        self.assertEqual(classify('耳机'), '耳机/音响')
        self.assertEqual(classify('白色无线耳机充电盒'), '耳机/音响')

    def test_collect_keywords_for_phone(self):
        internal, keywords, categories = collect_category_rule_keywords('Redmi 红米 5G手机')
        self.assertEqual(internal, '手机')
        self.assertIn('红米', keywords)
        self.assertIn('手机', categories)

    def test_anchor_l2_earphone_without_compound_keyword(self):
        internal, keywords, categories = collect_category_rule_keywords(
            '白色充电收纳盒',
            anchor_l2='耳机',
        )
        self.assertEqual(internal, '耳机/音响')
        self.assertIn('耳机', keywords)
        self.assertIn('耳机', categories)


class TestCategoryRulesMultiPath(unittest.TestCase):
    def test_fuses_category_rules_with_vector(self):
        from unittest.mock import patch

        from compare.recall.multi_path import recall_with_multi_path

        vec_spu = type('S', (), {'spu_id': 'train_0'})()
        rule_spu = type('S', (), {'spu_id': 'train_32000'})()
        vec = RecallHit(spu=vec_spu, skus=[], recall_score=1.0, recall_source='vector')
        rule = RecallHit(spu=rule_spu, skus=[], recall_score=0.5, recall_source='category_rules')

        with patch(
            'compare.recall.multi_path.recall_spus_by_category_rules',
            return_value=[rule],
        ):
            fused, label = recall_with_multi_path(
                [vec],
                recognition_text='GMT儿童双肩包',
            )
        self.assertEqual(label, 'multi_path')
        self.assertGreaterEqual(len(fused), 1)


if __name__ == '__main__':
    unittest.main()
