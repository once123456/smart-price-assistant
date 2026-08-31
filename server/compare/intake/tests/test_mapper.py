"""识图 attributes 归一化单测。"""
from django.test import SimpleTestCase

from compare.intake.mapper import (
    category_l1_for,
    normalize_recognition_attrs,
)


class TestNormalizeCategoryL1(SimpleTestCase):
    def test_canonical_names_passthrough(self):
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': '电子产品'})['categoryL1'],
            '电子产品',
        )
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': '服饰配饰'})['categoryL1'],
            '服饰配饰',
        )

    def test_old_prompt_aliases(self):
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': '电子'})['categoryL1'],
            '电子产品',
        )
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': '家庭和花园'})['categoryL1'],
            '家居园艺',
        )
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': '服装和配件'})['categoryL1'],
            '服饰配饰',
        )

    def test_english_aliases(self):
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': 'Electronics'})['categoryL1'],
            '电子产品',
        )
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': 'Apparel & Accessories'})[
                'categoryL1'
            ],
            '服饰配饰',
        )

    def test_empty_becomes_other(self):
        self.assertEqual(
            normalize_recognition_attrs({'categoryL1': ''})['categoryL1'],
            '其他',
        )

    def test_category_l1_for_from_l2(self):
        self.assertEqual(category_l1_for('手机'), '电子产品')
        self.assertEqual(category_l1_for('运动鞋'), '运动户外')
