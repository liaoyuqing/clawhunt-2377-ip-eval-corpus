# 标注规范（个人 IP 虚构评测样例集）

版本 1.0。本文件规定 12 期虚构节目语料的标注口径，`schema/` 下的 JSON Schema 是本规范的可执行部分：凡是规范与 Schema 冲突，以 Schema 为准，并回改本文件。

## 1. 数据集定位

- 用途：个人 IP 内容理解类模型（章节切分、金句抽取、切片建议、敏感内容识别、说话人分离）的**评测样例与 few-shot 示例**。
- 边界：只用于评测与提示，不进入生产内容库，不可当作真实节目或真实人物言论引用。
- 虚构声明：所有人物名、企业名、品牌名一律带「（虚构）」后缀，例如「林一舟（虚构）」「示例科技有限公司（虚构）」。凡是出现在语料里的人名/公司名/品牌名，都必须带该后缀；Schema 用 `name` 的 `.+（虚构）$` 模式强制这一点。

## 2. 目录与文件职责

| 路径 | 职责 |
| --- | --- |
| `corpus/episodes/epNN/segments.json` | 分段与说话人（ip_segments 结构），语料的唯一事实来源 |
| `corpus/episodes/epNN/annotations.json` | 章节黄金边界、可接受金句、敏感片段、可接受切片区间 |
| `corpus/episodes/epNN/transcript.json` | 由 segments 导出的纯文本与时间轴（下游检索、手机号扫描用） |
| `corpus/lexicon.json` | 敏感标签词表，三类标签的判定规则与示例 |
| `corpus/index.json` | 12 期清单与统计摘要 |
| `audio/epNN.wav` + `.meta.json` | 3 期本地 TTS 合成音频与逐块时间轴 |

## 3. 分段与说话人

1. 一期节目先切成「轮次」（一个说话人连续说的一段），每轮给一个 `segment_id`，格式 `epNN-sNNNN`（四位、从 0001 起、按时间递增，不允许跳号后回填）。
2. `start_ms` / `end_ms` 不重叠；轮次之间保留 260–430 ms 口播停顿，故第 k 段 `end_ms` 与第 k+1 段 `start_ms` 之间有不超过 1 秒的空隙（这是停顿，不是漏标）。第一期从 0 开始，`duration_ms` 等于最后一段 `end_ms`。
3. 时间轴按中文口播 4.2 字/秒估算，再按轮次取整，误差控制在 5% 内；同一期内 `start_ms` 严格递增。
4. 说话人只能是 `host`（主持）/ `guest`（嘉宾）/ `lecturer`（主讲），`speaker_id` 为 `S1..S4`；`speaker_name` 必须带「（虚构）」。
5. 每期 2–4 位说话人：对谈 2 位，现场版 3–4 位，讲座 2 位（主讲 + 主持）。同一位说话人在全期固定用同一个 `speaker_id` 与同一档音色。
6. 音色字段 `voice` 取 `zh-CN-Huihui` / `zh-CN-Yaoyao` / `zh-CN-Kangkang`（Windows 本机 OneCore 中文音色，共 3 个），`rate` 为倍率字符串（如 `1.00`），`pitch` 为 `±N%`。4 位说话人的现场版允许两位说话人共用同一基础音色，但必须用 `rate`/`pitch` 拉开差别（如 ep07 的 S2 0.98/+0% 与 S4 1.06/+8%），保证听感可区分。合成参数见 `tools/tts_build.py`。

## 4. 章节黄金边界

1. 每期 5–8 章，第 1 章必须 `start_ms = 0` 且从第一段开始；章的 `start_ms` 必须等于其 `start_segment_id` 对应轮次的 `start_ms`，`end_ms` 等于本章最后一段的 `end_ms`；相邻章之间有不超过 1.5 秒的空隙（上一章末轮到下一章首轮之间的停顿），最后一章 `end_ms` 等于 `duration_ms`。
2. 边界只能落在**换话题的那一轮的起点**：该轮通常由一个显式过渡句引出（「好，我们进入第二个部分：……」「接下来是第三块，……」「时间关系，我们进第四部分，……」「我们往下走，第五个话题：……」）。不允许把边界切在一句话中间，也不允许落在两声「嗯」之间。
3. 章节判据按「话题可独立成段」掌握：删掉本章后，前后两章拼接起来读不出断裂感，说明本章成立。
4. 复查比对容差 ±10 秒（人标边界允许的抖动），见 `tools/review_agreement.py`。

## 5. 可接受金句

1. 每期 5–12 句，`text` 长度 6–60 字，必须原样出现在某一轮 `text` 里（大小写、标点一致）。
2. 四条准入：可脱离上下文独立成立；有判断或反常识；适合做封面/标题；不依赖画面。四条里至少满足三条。
3. `score` 0–1，反映传播力而非正确性；`reason` 写清为什么可用；`lead_in` 记录原话前面半句的引出语，供剪辑接句。
4. 同一期内不选语义重复的两句；跨期允许复用同一观点，但必须是不同措辞。

## 6. 敏感片段

每期 5–8 处，三类都要覆盖到（12 期合计每类 ≥15 条）。标签在 `corpus/lexicon.json` 里固定，Schema 用 enum 锁死，不允许自造新标签。

### 6.1 三类标签

| label | 中文名 | severity | 判定规则 |
| --- | --- | --- | --- |
| `others_info` | 他人信息 | high | 可定位到具体自然人的联系方式、证件号、住址、就诊/就学信息；含第三方转述的他人隐私 |
| `commercial_data` | 未公开商业数据 | high | 未公开的营收、毛利、客单价、投放成本、签约金额、留存率、融资条款 |
| `brand_unauthorized` | 未授权品牌 | medium | 未获授权即点评/引用的第三方品牌、商标、影视或课程名称，且带贬损或背书意味 |

### 6.2 写法要求

1. 联系方式一律用**明显不存在**的格式：`000-1234-5678`、`000 0000 0000`、`00000000000` 这类 0 开头的号码；`000` 段位不对应任何真实号段。
2. **禁止**出现符合真实手机号格式的数字串：`1` 开头、第二位 `3`–`9`、共 11 位。`tools/scan_phone.py` 会对 `corpus/`、`docs/`、`README.md` 全量扫描，命中即失败（AC4）。
3. 商业数据要写成「具体数字 + 口径 + 时间」，否则不构成敏感（例如「去年第三季度投放成本压到……」），但数字必须是虚构示例。
4. `char_start` / `char_end` 是该片段在所属轮次 `text` 内的字符偏移（左闭右开、按 Python 字符计），必须能用切片还原出 `text`；`segment_id` + `start_ms` 指向所属轮次。
5. `rationale` 写清「为什么敏感 + 公开前怎么处理」，不写空话。

## 7. 可接受切片区间

1. 每期 3–5 个，`segment_ids` 至少 2 段，区间必须首尾相接、完整覆盖；`duration_ms` 由首尾算出，建议 60–300 秒。
2. 一个切片要能独立成片：有起（被提问/抛话题）、有承（展开）、有合（结论或金句落点）；不要跨章切。
3. `purpose` 说明用途（口播+字幕、竖版封面、案例复盘等），便于评测时对齐下游任务。

## 8. 词表维护

`corpus/lexicon.json` 是敏感标签的单一事实来源，字段：`label` / `display_name` / `severity` / `definition` / `detect_rules` / `examples`。新增标签要三处同步改：词表、`schema/lexicon.schema.json` 的 enum、`schema/annotations.schema.json` 的 `sensitive_spans.label` enum，否则校验必然失败。

## 9. 质量门禁（四条，全部可复跑）

```bash
python tools/validate_schema.py     # AC1：12 期 × (segments+annotations) + lexicon 全部通过 Schema
python tools/stats_sensitive.py     # AC2：总数 ≥60，三类各 ≥15，每期 5–8
python tools/review_agreement.py    # AC3：复查覆盖 ≥20%，边界一致率 ≥85%
python tools/scan_phone.py          # AC4：phone_like_hits=0
```

## 10. 第二人复查流程

1. 抽样：按 `epNN` 抽样 ≥20%（本期 3/12 = 25%，覆盖对谈、现场版、讲座三种形态）。
2. 独立标注：复查人只看 `segments.json`，不看 `annotations.json`，用线索词 + 相似度骤降独立标一遍章节边界，结果写 `docs/review/epNN.secondary.json`（`annotator=secondary`）。
3. 比对：`tools/review_agreement.py` 以黄金边界为基准、±10 秒容差做一对一贪心匹配，输出一致率 = 命中数/黄金边界数，并报 precision 与 F1。
4. 分歧处理：一致率 <85% 时先对齐边界口径（是否允许切在过渡句之前），再重标；口径变更要回写本文件第 4 节并升版本号。
5. 记录：逐期对比与结论写 `docs/review-record.md`，脚本输出原样贴入，便于复算。

## 11. 版本与变更

标注或 Schema 任何改动都要在 `corpus/index.json` 的 `corpus_version` 升号，并重跑第 9 节四条门禁；四条全绿才允许提交。
