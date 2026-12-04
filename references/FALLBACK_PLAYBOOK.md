# 异常处理手册（FALLBACK_PLAYBOOK）

| 异常情况 | 应对方式 | `status` |
|---|---|---|
| 文档加密/缺失 | 如实输出错误原因，禁止凭题目摘要捏造笔记 | `refused` / `failed` |
| 扫描页/图表缺失 | 标记受影响章节或页码为 `incomplete_due_to_missing_text` | `partial` |
| 超长文接近预算 | 先保证 `paper_card` 与核心 `section_notes` 落盘并校验，列明未覆盖章节 | `partial` |
| 原文未报告限制/样本量 | 在 `limitations` 与 `uncertainty` 明示“原文未报告”，严禁自行推断 | `success` / `partial` |
