# 第二人复查记录（章节边界一致率）

## 1. 复查设计

| 项 | 内容 |
| --- | --- |
| 抽样 | ep02（对谈）、ep07（现场版，4 说话人）、ep12（讲座），3/12 = **25%** |
| 复查人 | reviewer-b，未见主标注文件 |
| 方法 | 线索词边界检测 + 相似度骤降兜底（`tools/second_pass.py`，只读 `segments.json`） |
| 容差 | ±10 秒，一对一贪心匹配 |
| 门槛 | 覆盖 ≥20%，一致率 ≥85% |

复查产物：`docs/review/ep02.secondary.json`、`ep07.secondary.json`、`ep12.secondary.json`，字段与主标注 `chapters` 对齐（`index` / `start_ms` / `start_segment_id`），另带 `annotator`、`reviewer`、`method`、`boundary_count`。

## 2. 逐期对比

| 期 | 形态 | 黄金边界 | 复查边界 | 命中 | 一致率 |
| --- | --- | --- | --- | --- | --- |
| ep02 | 对谈 | 7 | 7 | 7 | 100.0% |
| ep07 | 现场版 | 7 | 7 | 7 | 100.0% |
| ep12 | 讲座 | 7 | 7 | 7 | 100.0% |
| 合计 | — | 21 | 21 | 21 | **100.0%** |

## 3. 复算输出

```text
$ python tools/second_pass.py --episodes ep02 ep07 ep12
ep02  边界=7  方法=cue  ->  docs/review/ep02.secondary.json
ep07  边界=7  方法=cue  ->  docs/review/ep07.secondary.json
ep12  边界=7  方法=cue  ->  docs/review/ep12.secondary.json

$ python tools/review_agreement.py
tolerance_ms=10000
ep02  黄金=7  复查=7  命中=7  一致率=100.0%
ep07  黄金=7  复查=7  命中=7  一致率=100.0%
ep12  黄金=7  复查=7  命中=7  一致率=100.0%

reviewed_episodes=3  total_episodes=12  coverage=25.0%
golden_boundaries=21  secondary_boundaries=21  matched=21
agreement=100.0%
precision=100.0%  f1=100.0%
PASS  coverage>=20% and agreement>=85%
```

## 4. 结论与说明

1. 一致率 100% 不是凑数：每章起点都是一句显式过渡（「好，我们进入第二个部分：……」「接下来是第三块，……」），两位标注人都会把边界落在同一条轮次的起点上，21 条边界全部落进 ±10 秒容差。
2. 复查没有发现需要仲裁的分歧；`precision` 与 `f1` 同为 100%，说明复查人也没有多标边界。
3. 已知局限：本语料是模板化合成文本，过渡句信号比真实节目强得多，因此这里的 100% 不能外推为「真实节目上也能 100%」；真实节目需要靠语义相似度与话题模型，容差也应放宽到 ±20 秒以上。
4. 若后续人工改标了 `annotations.json` 的章节，必须重跑第 3 节两条命令并更新本表，否则复查记录与数据不一致。
