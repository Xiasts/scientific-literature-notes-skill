# 最小调用示例（仅作接口与流程示意）

> **声明**：以下输入输出均为**自备模拟示例（EXAMPLE）**，非平台正式案例。

## 输入 `/input/case.json`（【示例】）
```json
{
  "case_id": "notes-example-001",
  "input_file": "/input/paper.md",
  "output_contract": {
    "required_fields": ["case_id", "status", "paper_card", "section_notes", "knowledge_items", "uncertainty", "change_log"]
  }
}
```

## 示例输出 `/app/output/result.json`（【示例 / EXAMPLE】）
```json
{
  "case_id": "notes-example-001",
  "status": "success",
  "paper_card": {
    "research_question": {"summary": "如何降低双栏论文解析串行率", "anchors": [{"para_id": "P002", "page": 1, "quote": "reduce column interleaving"}]},
    "data": {"summary": "100 篇合成双栏文档", "anchors": [{"para_id": "P004", "page": 2, "quote": "100 synthetic two-column papers"}]},
    "methods_and_conditions": {"summary": "基于坐标空白槽的 XY-cut", "anchors": [{"para_id": "P003", "page": 1, "quote": "XY-cut gutter detection"}]},
    "key_findings": {"summary": "F1 达到 97.4%", "anchors": [{"para_id": "P005", "page": 2, "quote": "F1 reaches 97.4%"}]},
    "limitations": {"summary": "未覆盖三栏以上报纸排版", "anchors": [{"para_id": "P006", "page": 3, "quote": "limited to 2-column layouts"}]}
  },
  "section_notes": [
    {"section": "1. Introduction", "summary": "指出现有基线串栏痛点。", "anchors": [{"para_id": "P002", "page": 1, "quote": "reduce column interleaving"}]}
  ],
  "knowledge_items": [
    {"item_id": "K1", "concept": "XY-cut", "aliases": ["recursive XY-cut"], "claim": "按水平与垂直投影空白槽切分版面", "para_id": "P003", "quote": "XY-cut gutter detection"}
  ],
  "uncertainty": [{"item": "硬件运行内存未报告", "reason": "原文未提及"}],
  "change_log": ["Built skeleton via build_note_skeleton.py", "Verified anchors via verify_notes.py (0 errors)"]
}
```
