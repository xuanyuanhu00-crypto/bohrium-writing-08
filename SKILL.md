---
name: intro-related-work
description: 基于给定科研材料（论文 PDF、事实底稿、实验结果）撰写可核验的引言与相关工作：研究背景落到真实脉络，相关工作按问题/方法路线分组比较，研究空白由已引文献缺口推出，贡献与方法、图表、实验一一对应，全部引用可逐条回溯。当用户要求"写引言""整理相关工作""补引用""核对贡献""写 related work/introduction"，或输入为科研案例材料并要求生成、改写、校对引言与相关工作等结构化写作产物时使用。不适用于：脱离给定材料凭记忆撰写、编造文献、无材料的自由综述写作。
---

# intro-related-work：引言与相关工作写作

从给定科研材料出发，产出四件套写作产物：**引言与相关工作稿件**（可编辑 Markdown/LaTeX）、**证据映射表**（事实—来源逐条对应）、**相关工作比较矩阵**（分组依据与维度对比）、**贡献对照表**（贡献—证据对齐），外加 `result.json`（状态、核验计数、不确定性）。设计目标对应四个评分问题：立得住、分得清、说得实、对得上。

## 诚实性硬规则（优先级最高）

1. 不使用材料之外的事实、数字、文献。材料未给的元数据（作者、年份、期刊）写"未标明，待人工确认"，不得凭记忆补全。
2. 转述他人工作时，关键数值与结论必须带逐字引文和锚点（语法见 `references/anchor-format.md`），引文自提取文本复制，不得改写。
3. 研究空白必须由证据映射表中已记录的局限、未覆盖场景或冲突结论推出，并链接到具体来源；无法由材料推出的判断显式标注"【作者判断】"。
4. 贡献条目只写材料中实际存在的方法、图表、实验结果；每条贡献在贡献对照表中有对应证据位置，无证据的贡献删除或标注待确认。
5. 材料缺失、材料冲突、无法判断分别显式标注；部分完成也产出可用的部分结果并标明覆盖范围。

## 工作流程（按序执行，每阶段完成后立即落盘）

### 0. 读取任务与约束
- 读 `/input/task.md` 与 `/input/case.json`（交互使用时为用户直接给出的材料与要求）。
- 记录：case_id、output_contract 全部字段（最终 `result.json` 必须原样包含）、目标体裁与受众、语言、篇幅、引用格式、给定材料清单。
- **不凭文件名或领域标签假设内容**，以实际提取文本为准。材料清单为空 → 状态 `cannot_judge`，说明原因。

### 1. 提取材料文本
对每个 PDF 运行：`python scripts/extract_pages.py <pdf> /app/work/pages/<source_id>.json`（source_id 取 S1、S2、…）。
- 扫描件（low_text_pages 过多）→ 用 OCR 工具或将该源标记为"仅部分可用"（见 `references/edge-cases.md`）。
- 非 PDF 材料（事实底稿、实验记录、Markdown/文本）直接读取，同样登记 source_id。
- 建立**来源登记表**：source_id、文件路径、提取器、页数、从实际文本读到的标题/作者/年份/出处（读不到写"未标明"）。

### 2. 建立证据映射表
以 `assets/evidence-map.template.md` 为骨架，为每个来源填一张证据卡：问题设定、方法路线、关键结果（数值＋条件＋锚点＋逐字引文）、作者自述局限、可推出的空白钩子。
- 同时从各 PDF 参考文献节提取条目草稿：`python scripts/build_bib.py /app/work/pages/<sid>.json /app/work/bib/<sid>.bib.json`，据此核对哪些工作在材料中有全文、哪些只有题录（只有题录的引用标注"题录级，未读全文"）。
- 本文自身工作（case 给出的方法、图、表、实验结果）同样建卡，作为贡献对照的证据池。

### 3. 相关工作分组与比较
按 `references/grouping-dimensions.md` 选择分组维度（问题设定 / 方法路线 / 数据与评价方式），填写 `assets/comparison-matrix.template.md`：
- 每组命名指向技术路线或问题变体，不按时间罗列；同组在同一维度上比较取舍。
- 转述必须与证据卡一致；组间差异、共同局限显式写出，作为第 4 步的输入。

### 4. 推导研究空白
按 `references/gap-derivation.md` 的三种合法路径（共同局限 / 未覆盖场景 / 冲突结论）从证据映射表推出空白，每条空白注明：依据哪些来源的哪些局限、本文哪条贡献对应填补。推不出的空白不写。

### 5. 撰写稿件
以 `assets/manuscript.template.md` 为骨架，按任务要求的语言与篇幅写：研究背景 → 相关工作（分组）→ 研究空白 → 贡献列表。
- 引用格式按任务指定（数字编号 / 作者-年份），未指定时用数字编号；格式规则见 `references/citation-formats.md`。
- 每个事实性论断句内绑定引用；每个引用落在具体论断上，不做装饰性引用。
- 每条贡献以 `C1`、`C2`… 编号，填写 `assets/contribution-map.template.md`，与第 2 步证据池中的方法/图/表/实验一一对应。

### 6. 机检与修订
为核对稿保留每个论断的引用键、逐字引文和页锚点，每个待核对的论断单独一行。按实际来源建立 `/app/work/citation-sources.json`，格式如 `{"1":"S1","2":null,"wang 2022b":"S3"}`。`null` 仅表示题录可查，在核对稿标注「题录级」，不据此推出论文的具体结果。

```bash
python scripts/check_citations.py <核对稿.md> /app/work/pages /app/work/bib <贡献对照表.md> \
  --source-map /app/work/citation-sources.json --report /app/work/citation-report.json
```

- 核对报告检查文献条目重号、引用和文献表的同步、引用键与引文所属来源（引文即使在语料中能找到、只要挂错文献即判失败）、引文所在页、贡献编号配对、贡献行的证据指针（本文图/表/实验或锚点）、空白行的来源标注，以及研究空白节的论断是否带支撑引用。引文逐字核验在宽松匹配（空白、连字符、大小写差异容忍）通过后再做数字保真检查：引文中的每个数字 token（含正负号、小数点、比较符，千分位可归一）必须在被引页范围内逐字出现，`-25` 写成 `+25`、`3.5` 写成 `35`、`<80%` 写成 `>80%` 均判失败。模型再按原句核对论断的条件、强度和适用边界。
- 退出码非 0 → 逐项修复后重跑，直至通过或将无法修复项写入 `result.json` 的 `uncertainty`/`manual_confirm`。
- 核验计数写入 `result.json` 的 `verification` 字段；机检未通过不得宣称"已核对"。

### 7. 输出
写入 `/app/output`（交互使用为用户指定目录）：
- `manuscript.md`（引言＋相关工作成稿，含参考文献表）；如环境有 LaTeX/Office 渲染器且任务要求，另出 PDF/DOCX 预览。
- `evidence-map.md`、`comparison-matrix.md`、`contribution-map.md`、`change-log.md`（修改差异与人工确认项）。
- `result.json`：结构见 `references/output-contract.md`，含 case_id、output_contract 全部原字段、status（`success / partial / cannot_judge / failed`）、sources、verification、uncertainty、manual_confirm。

## 预算与稳定性

- 评测预算有限（约 64 次模型请求 / 900 秒）：**每完成一个阶段立即写盘**，先产出可用的部分结果再逐步完善；长材料分批处理、分批落盘。
- 重复运行应产生一致结果：所有中间产物（pages.json、bib.json、证据卡）幂等可复用，重跑时先检查已存在的中间文件。
- 模型请求紧张时优先保证：稿件成稿 → 引用机检通过 → result.json 完整。

## 异常处理速查

扫描件、加密 PDF、双栏错序、参考文献格式混杂、材料冲突、题录级引用、语言切换、篇幅超限、文献库为空：见 `references/edge-cases.md`。

## 资源清单

- `scripts/extract_pages.py`：PDF 分页文本提取（pdftotext → pypdf 回退，仅标准库＋外部工具）。
- `scripts/build_bib.py`：从提取文本中切出参考文献节，生成条目草稿供核对。
- `scripts/check_citations.py`：引用—文献一一对应、引文逐字核验（含正负号/小数点/比较符的数字保真检查）、贡献编号配对的机检。
- `assets/`：稿件、证据映射、比较矩阵、贡献对照四个模板。
- `references/`：分组维度、空白推导、引用格式、锚点语法、边缘情况、输出契约。
- `examples/`：最小调用示例（示意输出，非正式测试结果）。
