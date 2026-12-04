---
name: structured-literature-notes
description: >
  Section-aligned scientific paper summarization and structured note-taking skill producing unified
  comparable paper cards (research_question, data, methods_and_conditions, key_findings, limitations),
  true-section-ordered notes, condition-bound claims (never stripping sample/domain bounds or null
  results), deduplicated searchable knowledge items with aliases, and exact para_id/page/verbatim-quote
  provenance anchors for /app/output/result.json.
version: 2.0.0
tags: [summarization, structured-notes, paper-card, provenance-anchors, condition-preservation]
---

# Structured Literature Notes — 章节严格对齐与条件守恒强溯源笔记技能

本 Skill 面向论文总结与结构化笔记任务，聚焦突破基础 Agent 的四类典型失分：**对得上（严格随原文章节顺序构建而非乱套模板）、留得住（结论与指标必须附带样本/数据集/超参/负结果等成立边界，绝不缩水为无条件口号）、找得回（每条结构化卡片与知识条目精确绑定 `para_id`/`page`/`quote` 锚点）、用得上（产出可横向比较 Paper Card、去重缩写字典与可直接检索的 Markdown 笔记）**。

> **容器路径约定**：评测容器固定于 `/skills/weekly-skill`，脚本通过 `python3 /skills/weekly-skill/scripts/{build_note_skeleton,verify_notes}.py` 调用。高分笔记写法模板见 [`references/RESEARCH_NOTE_SYNTHESIS_GUIDE.md`](references/RESEARCH_NOTE_SYNTHESIS_GUIDE.md)、[`references/USAGE.md`](references/USAGE.md)、[`references/EXAMPLES.md`](references/EXAMPLES.md) 与 [`references/FALLBACK_PLAYBOOK.md`](references/FALLBACK_PLAYBOOK.md)。

---

## 一、核心制卡与条件保留方法论

1. **忠于论文真实章节骨架（严禁模板硬套）**：
   - 先运行 `build_note_skeleton.py` 锁定原文真实章节顺序 `section_outline` 与段落锚点 `P001..Pnnn`；
   - `section_notes` 按原文真实章节流（跳过纯参考文献/致谢，但**绝不遗漏方法、实验设置与局限/讨论章节**）梳理每节研究意图、操作条件、核心定量发现与承接逻辑。
2. **结论携带成立边界与阴性/局限账本**：
   - 任何性能提升（如 `MAE = 0.012 eV`）必须同框写清数据集（`QM9`）、关键物理/超参前提（`r = 5.0 A`, `300 K`, 晶态训练集）以及**文章自述失败边界**（`r < 3.0 A` 或无定形体系退化）；
   - 未报告项（训练 epoch、显卡型号、置信区间）显式纳入 `uncertainty`，**绝不按常见套路私自脑补**。
3. **条目级原文锚点闭环 + 术语缩写规范化**：
   - `paper_card` 五大对比槽位、`section_notes` 与 `knowledge_items` 均须附带真实 `para_id` + 短 `quote`；`knowledge_items` 合并同义词及缩写 `aliases`，方便多篇笔记横向并表检索。
4. **双产物交付 + 早落盘**：
   - 严格遵循 `/input/case.json` `output_contract` 全字段先写入 `status="partial"` 的 `/app/output/result.json`，并导出人类友好的 `/app/output/notes.md`。

---

## 二、标准执行流程（预算 64 req / 900s）

### Step 0 — 读取输入契约与提取重点
读取 `/input/case.json`、`task.md` 与 `/environment/resources.yaml`（若存在），明确 `case_id`、`output_contract` 全字段结构、输入文献路径及笔记重点侧重（方法复现导向 / 结论对比导向 / 跨篇建卡）。

### Step 1 — 章节骨架与局限/定量线索索引（1 条命令）
```bash
python3 /skills/weekly-skill/scripts/build_note_skeleton.py /input --out /app/work/note_skeleton.json
```
自动支持 `.pdf`/`.docx`/`.md`/`.txt`/`.tex`/`.json` 及 `case.json`/`task.md` 内嵌全文，直接定位 `section_outline`、`limitation_candidate_para_ids` 与 `quantitative_candidate_para_ids`。

### Step 2 — 三层结构化笔记组装并落盘
基于 `note_skeleton.json` 填写 `/app/output/result.json`（先写 `partial` 再精修）与 `/app/output/notes.md`：
1. `paper_card`（可跨篇横比五槽位 + 原文锚点）；
2. `section_notes`（全非空章节逐章覆盖 + 上下节逻辑衔接 + 锚点）；
3. `knowledge_items`（方法/材料/指标三元组 + `aliases` + 成立条件 + `para_id`/`quote`）；
4. `uncertainty` & `change_log`。

### Step 3 — 章节覆盖率、锚点与契约核验（1 条命令收尾）
```bash
python3 /skills/weekly-skill/scripts/verify_notes.py \
  --result /app/output/result.json \
  --skeleton /app/work/note_skeleton.json \
  --case /input/case.json
```
门禁检查全部非空原文章节覆盖率、全部 `para_id` 存在性、`quote` 逐字一致性及 `output_contract` 完备性。修复全部 `errors` 并确认最终诚实 `status` 后完成任务。
