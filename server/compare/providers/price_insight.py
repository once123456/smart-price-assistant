"""比价洞察文案 Provider（预留）。见 docs/ARCHITECTURE.md#future-providers."""


class NullPriceInsight:
    name = 'null'

    def summarize(self, stats: dict, items: list) -> dict:
        return {}
