"""预留：长时价格预测（虚线）Provider stub。"""


class NullPriceForecast:
    name = 'null'

    def forecast(self, product_id: str, points: list) -> list:
        return []


class RulePriceForecast:
    """占位：从末点外推 7 天平线，供联调 forecastPoints 字段。"""

    name = 'rule_v1'

    def forecast(self, product_id: str, points: list) -> list:
        if not points:
            return []
        last = points[-1]
        return [{
            'date': last['date'],
            'price': last['price'],
            'kind': 'forecast',
        }]
