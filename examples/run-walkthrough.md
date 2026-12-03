# 最小调用示例（示意输出，非正式测试结果）

本示例展示一次完整的调用流程与产物形态。输入为**合成材料**（两段虚构文本、两条虚构题录），仅用于说明接口，不构成任何真实研究结论，也不代表平台固定案例。

## 输入

- `case.json`：`{"case_id": "demo-synthetic-01", "output_contract": {"manuscript": "...", "sources": "...", "verification": "...", "status": "..."}}`（示意）
- `task.md`：为给定材料撰写引言与相关工作，中文，约 800 字，数字编号引用。
- 材料：`S1.json`（由 extract_pages.py 从 PDF 提取；本示例为手工构造的两页文本）。

## 调用序列

```bash
python scripts/extract_pages.py /input/paper1.pdf /app/work/pages/S1.json
python scripts/build_bib.py /app/work/pages/S1.json /app/work/bib/S1.bib.json
# Agent 填写 evidence-map.md / comparison-matrix.md / contribution-map.md，撰写 manuscript.md
python scripts/check_citations.py /app/output/manuscript.md /app/work/pages /app/work/bib /app/output/contribution-map.md
```

## 示意输出（节选，合成数据）

manuscript.md：

```markdown
锌碘电池已有工作在静态条件下达到 180 mAh g-1 的容量[1]，另有工作关注碘正极[2]。
然而动态工况下的穿梭效应仍未解决（依据 S1 自述局限，见证据映射表）。
- **C1**：提出动态工况测试方法。
- **C2**：给出穿梭效应定量结果。
## 参考文献
[1] Smith A. Zinc batteries. J Power Sources, 2020.
[2] Wang B. Iodine cathodes. Nat Energy, 2023.
```

证据映射表中的对应条目（锚点＋逐字引文）：

```markdown
- 关键结果：容量 180 mAh g-1（静态条件）｜引文："achieves a capacity of 180 mAh g-1 under static conditions" [S1 p.1]
```

check_citations.py 实际输出（本示例在 Windows + Python 3 下真实运行）：

```
quote anchors verified: 1; problematic: 0; anchors without quote: 0
numeric citations: 2 distinct; bibliography entries: 2; missing entries: 0; uncited entries: 0
contribution IDs: manuscript=2 map=2 mismatched=0
RESULT: PASS (0 violations, 0 notes)
```

负例自检（将 `[1]` 改为无对应条目的 `[9]`）输出 `VIOLATION: citation [9] has no bibliography entry`，退出码 1——机检确实能抓到引用—文献失配。

## result.json（示意）

```json
{
  "case_id": "demo-synthetic-01",
  "status": "success",
  "manuscript": "/app/output/manuscript.md",
  "sources": [{"source_id": "S1", "usable": true}],
  "verification": {"quote_anchors_verified": 1, "quote_anchors_failed": 0,
                   "citations_distinct": 2, "bibliography_entries": 2,
                   "missing_entries": 0, "uncited_entries": 0,
                   "contribution_ids_matched": true, "exit_code": 0},
  "uncertainty": [],
  "manual_confirm": [],
  "material_gaps": [],
  "notes": "合成示例，非正式测试结果"
}
```
