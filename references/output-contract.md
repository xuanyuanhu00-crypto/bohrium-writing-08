# result.json 输出契约

## 顶层结构

```json
{
  "case_id": "<照抄 case.json 的 case_id>",
  "status": "success | partial | cannot_judge | failed",
  "outputs": {
    "manuscript": "/app/output/manuscript.md",
    "evidence_map": "/app/output/evidence-map.md",
    "comparison_matrix": "/app/output/comparison-matrix.md",
    "contribution_map": "/app/output/contribution-map.md",
    "change_log": "/app/output/change-log.md",
    "previews": []
  },
  "sources": [
    {"source_id": "S1", "path": "/input/xxx.pdf", "extractor": "pdftotext",
     "n_pages": 12, "usable": true, "note": ""}
  ],
  "verification": {
    "script": "scripts/check_citations.py",
    "quote_anchors_verified": 0,
    "quote_anchors_failed": 0,
    "citations_distinct": 0,
    "bibliography_entries": 0,
    "missing_entries": 0,
    "uncited_entries": 0,
    "contribution_ids_matched": true,
    "exit_code": 0
  },
  "uncertainty": ["题录级引用 R1 未读全文", "…"],
  "manual_confirm": ["目标期刊引用格式未指定，按数字编号兜底", "…"],
  "material_gaps": ["S2 为扫描件，仅元数据可用", "…"],
  "notes": "阶段性说明；partial 时写清覆盖范围与缺口"
}
```

## 硬规则

1. `case.json` 的 `output_contract` 中列出的全部字段必须**原样**出现在 result.json 中（字段名、层级不变）；本契约字段是底座，output_contract 字段优先。
2. `status` 取值与 references/edge-cases.md 的判定一致；partial/cannot_judge/failed 必须在 notes 中写明原因与已完成范围。
3. `verification` 的数字照抄 check_citations.py 的实际输出；机检未跑或未通过时 exit_code 如实填写，不得写 0。
4. `uncertainty`（结果层面的不确定）与 `manual_confirm`（需人工决定的事项）分开记录；`material_gaps` 专记材料缺失。
5. 不填基准分数、不填未发生的运行指标；评测运行信息由平台记录。

## change-log.md 结构

```markdown
# 修改记录
| 时间/阶段 | 文件 | 修改内容 | 原因/依据 |
## 人工确认项
## 材料缺口
## 版本差异（若有多次迭代：v1 → v2 改了什么）
```
