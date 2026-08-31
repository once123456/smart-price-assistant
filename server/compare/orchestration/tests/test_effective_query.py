"""effective_query / supplement_from_body 单测。"""
import unittest
from types import SimpleNamespace

from compare.orchestration.effective_query import body_field, supplement_from_body


class TestSupplementFromBody(unittest.TestCase):
    def test_explicit_empty_supplement_does_not_fallback_db(self):
        task = SimpleNamespace(
            query_supplement_json={'preferences': {'gift': 0.8}},
        )
        body = {'supplementJson': {}}
        self.assertEqual(supplement_from_body(body, task), {})

    def test_missing_supplement_falls_back_db(self):
        task = SimpleNamespace(
            query_supplement_json={'keywords': ['手机']},
        )
        body = {'taskId': 't1'}
        self.assertEqual(supplement_from_body(body, task), {'keywords': ['手机']})

    def test_body_field_distinguishes_empty_list(self):
        body = {'existingTags': []}
        self.assertEqual(body_field(body, 'existingTags'), [])
        self.assertIsNone(body_field(body, 'missing'))


if __name__ == '__main__':
    unittest.main()
