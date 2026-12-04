# 使用与方法说明（USAGE）

## 1. 适用场景与核心能力
- **聚焦方向**：严格对齐原文章节流的科研结构化笔记（三层产物：`paper_card` 五栏对比卡片 + `section_notes` 分章精要 + `knowledge_items` 去重知识点），确保每条结论具备成立条件、限制与段级 `para_id` + 逐字 `quote` 锚点。
- **适用输入**：支持 `.pdf`、`.docx`（标准库 XML 解析）、`.md`、`.txt`、`.json`，或直接传入 `/input` 目录。

## 2. 依赖与运行方式
- **零外部包强依赖**：纯 Python ≥ 3.8 标准库可运行全部骨架构建与锚点验证；读取 `.pdf` 时自动使用预装 `pymupdf` (`fitz`) 或 Poppler `pdftotext -bbox-layout`。

## 3. 调用步骤与自查门禁
1. **抽取真实章节骨架与线索**：
   ```bash
   python3 /skills/weekly-skill/scripts/build_note_skeleton.py /input --out /app/work/note_skeleton.json
   ```
   输出真实 `section_outline`、每段 `para_id`/`page`、`limitation_candidate_para_ids`（局限/适用边界段落线索）及 `quantitative_candidate_para_ids`（定量数值段落线索）。
2. **汇编三层笔记并早落盘**：先向 `/app/output/result.json` 写出带 `status="partial"` 与 `output_contract` 全字段的版本，并同步导出可编辑笔记 `/app/output/notes.md`。
3. **锚点、章节覆盖与契约校验**：
   ```bash
   python3 /skills/weekly-skill/scripts/verify_notes.py \
     --result /app/output/result.json \
     --skeleton /app/work/note_skeleton.json \
     --case /input/case.json
   ```
   确认 `"valid": true`、`error_count == 0`、所有非空正文章节覆盖完毕且全部锚点在原文可逐字检索后完成。

## 4. 已知限制
- 若源论文缺少某些实验超参数、统计显著性或样本量信息，严禁按通用常识补齐，必须在 `paper_card` 对应槽位标 `unreported` 并汇入 `uncertainty`。
