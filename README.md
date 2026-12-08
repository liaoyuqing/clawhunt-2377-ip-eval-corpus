# 个人 IP 虚构评测样例集（ip-eval-corpus）

12 期虚构节目的结构化语料，用于个人 IP 内容理解类模型（章节切分、金句抽取、切片建议、敏感内容识别、说话人分离）的评测与 few-shot。节目内容、人物、企业全部虚构，只做评测样例，不进生产内容库。

四条验收全部可复跑：

| 验收 | 命令 | 期望输出 |
| --- | --- | --- |
| AC1 12 期 × JSON Schema 校验 | `python tools/validate_schema.py` | `episodes=12 files_ok=25 files_failed=0` |
| AC2 敏感片段 ≥60、三类各 ≥15 | `python tools/stats_sensitive.py` | `sensitive_total=72`、三类各 24、`PASS` |
| AC3 复查覆盖 ≥20%、边界一致率 ≥85% | `python tools/review_agreement.py` | `coverage=25.0%`、`agreement=100.0%`、`PASS` |
| AC4 无真实手机号格式 | `python tools/scan_phone.py` | `phone_like_hits=0`（扫描 54 个文本文件） |

## 目录结构

```text
ip-eval-corpus/
├─ README.md
├─ requirements.txt
├─ corpus/
│  ├─ index.json                  # 12 期清单 + 统计摘要
│  ├─ lexicon.json                # 敏感标签词表（三类）
│  └─ episodes/ep01..ep12/
│     ├─ segments.json            # 分段与说话人（ip_segments）
│     ├─ annotations.json         # 章节/金句/敏感片段/切片区间
│     └─ transcript.json          # 纯文本与时间轴（检索、手机号扫描用）
├─ audio/
│  ├─ ep04.wav  ep04.meta.json
│  ├─ ep07.wav  ep07.meta.json
│  └─ ep10.wav  ep10.meta.json
├─ schema/
│  ├─ segments.schema.json        # ip_segments
│  ├─ annotations.schema.json
│  └─ lexicon.schema.json
├─ tools/
│  ├─ build_corpus.py             # 语料生成（12 期全量重生成）
│  ├─ episodes.py  banks.py       # 期次配置 / 句式与词池
│  ├─ tts_build.py  tts_synth.ps1 # 本地离线 TTS 合成（3 期音频）
│  ├─ validate_schema.py          # AC1
│  ├─ stats_sensitive.py          # AC2
│  ├─ second_pass.py              # 第二人复查（抽样标边界）
│  ├─ review_agreement.py         # AC3
│  └─ scan_phone.py               # AC4
├─ docs/
│  ├─ annotation-spec.md          # 标注规范
│  ├─ review-record.md            # 复查记录与一致率
│  └─ review/ep02|ep07|ep12.secondary.json
└─ tests/test_acceptance.py       # pytest：四条验收 + 结构不变量
```

## 12 期清单

| 期 | 标题 | 形态 | 说话人 | 分段 | 字数 | 章 | 音频 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ep01 | 定位：先决定不服务谁 | 对谈 | 2 | 175 | 9604 | 7 | - |
| ep02 | 日更的产能从哪里来 | 对谈 | 2 | 196 | 10990 | 7 | - |
| ep03 | 一场直播拆成四十条短视频 | 对谈 | 2 | 193 | 10611 | 7 | - |
| ep04 | 访谈里的提问，怎么问到人心里 | 对谈 | 2 | 198 | 11032 | 7 | audio/ep04.wav |
| ep05 | 个人 IP 的商业化边界 | 对谈 | 2 | 190 | 10608 | 7 | - |
| ep06 | 内容团队从一个人到五个人 | 对谈 | 2 | 192 | 10397 | 7 | - |
| ep07 | 会员空间开放日：企业内容共创工作坊 | 现场版 | 4 | 196 | 10921 | 7 | audio/ep07.wav |
| ep08 | 线下沙龙：把老板的经验变成可复用的内容资产 | 现场版 | 3 | 174 | 9607 | 7 | - |
| ep09 | 路演点评：十二个项目的三分钟陈述 | 现场版 | 4 | 197 | 10994 | 7 | - |
| ep10 | 个人 IP 的选题工程学 | 讲座 | 2 | 200 | 11238 | 7 | audio/ep10.wav |
| ep11 | 内容合规：什么能说，什么不能说 | 讲座 | 2 | 174 | 9610 | 7 | - |
| ep12 | 从内容到产品：知识付费的三条路径 | 讲座 | 2 | 197 | 10741 | 7 | - |

合计 126,353 字；每期 9,000–12,000 字，7 章，2–4 位说话人。

## 字段说明

### segments.json（ip_segments）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `episode_id` | string | `ep01`..`ep12` |
| `episode_title` | string | 期标题 |
| `format` | enum | `interview` / `live` / `lecture` |
| `language` | string | 固定 `zh-CN` |
| `sample_rate_hz` | const | 16000（与 audio/ 一致） |
| `duration_ms` | int | 全期时长，等于最后一段 `end_ms` |
| `char_count` | int | 全期正文字数（9000–12000） |
| `speakers[]` | object | `speaker_id`(S1..S4) / `name`（必须带「（虚构）」）/ `role`(host\|guest\|lecturer) / `voice`(zh-CN-Huihui\|Yaoyao\|Kangkang) / `rate` / `pitch` |
| `segments[]` | object | `segment_id`(`epNN-sNNNN`) / `idx` / `start_ms` / `end_ms` / `speaker_id` / `speaker_name` / `text` / `char_count` |

分段按时间排序、`start_ms` 严格递增且不重叠；轮次之间保留 260–430 ms 口播停顿，因此相邻两段的 `end_ms` 与下一段 `start_ms` 之间有不超过 1 秒的空隙（章与章之间同理，空隙不计入任何一章）。

### annotations.json

| 字段 | 数量 | 说明 |
| --- | --- | --- |
| `chapters[]` | 5–8 | `chapter_id` / `index` / `title` / `start_ms` / `end_ms` / `start_segment_id`；第 1 章从 0 开始，末章到 `duration_ms` |
| `quotes[]` | 5–12 | `quote_id` / `text`(6–60 字，必须原样出现在某段) / `segment_id` / `start_ms` / `score`(0–1) / `reason` / `lead_in` |
| `sensitive_spans[]` | 5–8 | `span_id` / `label`(others_info\|commercial_data\|brand_unauthorized) / `text` / `segment_id` / `char_start` / `char_end` / `start_ms` / `severity`(high\|medium\|low) / `rationale` |
| `clip_ranges[]` | 3–5 | `clip_id` / `start_ms` / `end_ms` / `duration_ms` / `segment_ids`(≥2) / `purpose` |
| `schema_version` / `episode_id` / `annotator` | — | 元信息 |

敏感三类定义见 `docs/annotation-spec.md` 第 6 节与 `corpus/lexicon.json`；`char_start`/`char_end` 是片段在所属轮次 `text` 内的偏移（左闭右开），可用切片还原。

### audio/*.meta.json

`episode_id` / `wav` / `sample_rate_hz` / `channels` / `sample_width_bytes` / `duration_ms` / `total_bytes` / `chunks[]`（`index` / `speaker_id` / `voice` / `rate` / `pitch` / `start_ms` / `end_ms` / `segment_ids` / `text_chars`）。

## 从零复现

```bash
# 1) 依赖（Python 3.9+）
python -m venv .venv && . .venv/Scripts/activate   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

# 2) 重生成 12 期语料（确定性种子，逐期字数校准到 9000–12000）
python tools/build_corpus.py

# 3) 四条验收
python tools/validate_schema.py
python tools/stats_sensitive.py
python tools/second_pass.py --episodes ep02 ep07 ep12
python tools/review_agreement.py
python tools/scan_phone.py

# 4) 单元测试
python -m pytest -q
```

## 音频（本地 TTS，无联网）

- 音色来源：Windows 本机 OneCore 中文语音，走 `Windows.Media.SpeechSynthesis`（PowerShell 5.1），SSML `prosody` 调 `rate`/`pitch` 区分说话人；不调用任何云 TTS。
- 采样参数：16 kHz / 16-bit / 单声道 PCM WAV，与 `sample_rate_hz` 一致。
- 覆盖范围：ep04（2 位说话人，Huihui + Kangkang）、ep07（4 位说话人，Huihui / Kangkang×2 / Yaoyao，其中 S2 与 S4 同用 Kangkang，靠 `rate` 0.98 vs 1.06 与 `pitch` +0% vs +8% 区分）、ep10（2 位说话人）；**每期只合成开场约 3 分钟**（11–16 个 chunk），用于转写与说话人分离评测的可听样例；完整一期约 35–44 分钟、单文件约 70 MB，不适合随仓库分发。
- 重建：`python tools/tts_build.py --episodes ep04 ep07 ep10 --minutes 3`（加 `--minutes 40` 可合成全时长；需要 `powershell.exe` 与中文语音包）。
- `.meta.json` 记录每个 chunk 的时间轴与对应 `segment_ids`，可直接用于对齐评测。

## 已知限制

1. 语料是**模板化合成文本**（句库轮转 + 观点池组合，单句每期最多复用 3–4 次），不是真人稿件；适合评测格式与管线，不适合当作自然语言分布的代表样本。
2. 章节过渡句偏显式，语义边界比真实节目清楚，因此边界一致率 100% 不能外推到真实节目（见 `docs/review-record.md` 第 4 节）。
3. 音频只有开场 3 分钟，且为 SAPI 音色，情感与停顿不如真人；说话人分离评测用它只能验证管线，不能评估真实场景鲁棒性。
4. 时间轴由字数/语速估算（4.2 字/秒），与合成音频的实际时长存在秒级差异；音频对齐以 `.meta.json` 的 chunk 时间轴为准。
5. 敏感标签只覆盖三类、每期 6 处，是**采样而非穷举**；真实场景需要更细的子类与更密的标注。

## 虚构与合规声明

所有人物（如「林一舟（虚构）」「周敏（虚构）」）、企业（如「示例科技有限公司（虚构）」）、品牌均为虚构，联系方式一律使用 `000` 开头的不可用格式；语料不含任何真实个人信息，`tools/scan_phone.py` 会拦截真实手机号格式。
