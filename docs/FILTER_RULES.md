# 筛选与 NL 规则对照（Mock / 规则 stub / Agent）

> 权威实现：`server/compare/filters/product_filters.py` · NL Agent：`compare/llm/nl_query` · 规则 fallback：`compare/llm/nl_query/rules.py`

## 列表筛选（ProductFilters）

| 字段 | Dev Mock (`client/src/mocks`) | 规则 `nl_rules` | DeepSeek Agent |
|------|------------------------------|-----------------|----------------|
| maxPrice | `N元`、`N以内` | `低于N`、`N元`、`以内` | `apply_list_filters` |
| minRating | `N分`、`性价比` | 同左 | 同左 |
| color | 黑/白 | 黑/白 | 同左 |
| keyword 女/男 | 标题正则 | `女`/`男生` 等 | 同左 |
| excludeBrands | 杂牌 | 杂牌 | 同左 |
| shop 自营 | — | `自营` | 同左 |

服务端 `apply_product_filters` 与 Mock 在「女/男关键词」「excludeBrands」上已对齐；Mock 模式仍可能与 **真实 API**（Agent）有差异，联调请用 `USE_REAL_LLM=true`。

## 综合推荐排序（recommend）

规则 stub 与 Mock `recommendScore` 公式一致：`rating * 0.4 + sales * 1e-5 - price * 0.001`（见 `compare/filters/tests/test_product_filters.py`）。

## rec 重排 Provider 名称

| 场景 | `name` |
|------|--------|
| 比价列表 | `rec_v0_recommend` |
| 首页 Alignment | `rec_v0_alignment` |

HTTP 响应 `_meta.rerankProvider` 仍为 `rec_v0.2.2`（引擎版本号）。
