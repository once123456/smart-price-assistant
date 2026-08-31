from compare.llm.text_utils import clean_llm_text_line, coerce_string_list


class TestCoerceStringList:
    def test_normal_list(self):
        assert coerce_string_list(['a', 'b']) == ['a', 'b']

    def test_json_string_array(self):
        raw = '["京东 (276.19 元) 价格也较低", "另一条"]'
        assert coerce_string_list(raw) == [
            '京东 (276.19 元) 价格也较低',
            '另一条',
        ]

    def test_string_iterated_as_chars_bug(self):
        """LLM 误传字符串时，旧逻辑会逐字符迭代出 [ 和 "。"""
        raw = '["京东 (276.19 元) 价格也较低"]'
        result = coerce_string_list(raw)
        assert '[' not in result
        assert '"' not in result
        assert result[0].startswith('京东')

    def test_filters_json_fragments(self):
        assert coerce_string_list(['[', '"', '有效内容']) == ['有效内容']

    def test_empty_and_none(self):
        assert coerce_string_list(None) == []
        assert coerce_string_list([]) == []
        assert coerce_string_list('') == []


class TestCleanLlmTextLine:
    def test_strips_wrapping_quotes(self):
        assert clean_llm_text_line('"hello"') == 'hello'

    def test_strips_brackets(self):
        assert clean_llm_text_line('["line"]') == 'line'
