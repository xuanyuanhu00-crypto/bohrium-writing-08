# -*- coding: utf-8 -*-
"""writing-08 回归夹具：两份自行构造的短材料（S1、S2）+ 可交付核对稿。

材料以 extract_pages.py 的输出格式直接构造（pages JSON），内容足够短，
关键句均可逐字核验。另提供经 matplotlib 生成真实 PDF 的可选路径，
用于 extract_pages.py 的端到端抽查。
"""
import json
import os

S1_TEXT = (
    "Interface Passivation in Perovskite Solar Cells\n"
    "L. Wang, J. Smith\n"
    "Abstract. Interface passivation reduces non-radiative recombination "
    "and raises certified efficiency to 25.7% in single-junction devices. "
    "However, the stability under damp heat was not evaluated in this work.\n"
    "References\n"
    "[1] K. Kim. Certified efficiency records. Joule, 2024.\n"
)

S2_TEXT = (
    "Machine Learning Screening of Hole Transport Materials\n"
    "W. Zhang, Y. Liu\n"
    "Abstract. Machine learning screening identifies hole transport "
    "materials with 40% lower cost than the empirical baseline. "
    "The model was trained only on small-molecule databases, so polymer "
    "donors are outside its coverage.\n"
    "References\n"
    "[1] M. Lee. Tandem architectures. Proc IEEE PVSC, 2024.\n"
)

# 正确核对稿：每个论断单独一行，引用键 + 逐字引文 + 页锚点齐全；
# [3] 为题录级引用并显式标注；研究空白两条均有所引文献支持；
# 贡献 C1/C2 对应本文（S0）的表 1 / 图 2。
CHECK_DRAFT = """# 引言与相关工作（核对稿）

## 1 引言与相关工作

界面钝化是提升钙钛矿器件效率的关键路线[1]，其核心结论是｜引文："Interface passivation reduces non-radiative recombination and raises certified efficiency to 25.7%" [S1 p.1]。
机器学习筛选显著降低空穴传输材料成本[2]，具体为｜引文："Machine learning screening identifies hole transport materials with 40% lower cost" [S2 p.1]。
柔性器件方向另有活跃工作[3]（题录级，未读全文），仅作脉络说明。

## 2 研究空白

已有钝化研究尚未评估湿热稳定性[1]，作者自述｜引文："the stability under damp heat was not evaluated" [S1 p.1]。
现有筛选模型缺乏聚合物体系覆盖[2]，原文限定为｜引文："The model was trained only on small-molecule databases" [S2 p.1]。

## 3 本文贡献

- **C1**：提出面向湿热场景的钝化评估流程（对应本文表 1）。
- **C2**：将筛选模型扩展至聚合物材料（对应本文图 2）。

## 参考文献

[1] Wang L, Smith J. Interface passivation in perovskite solar cells. 出处未标明, 年份未标明.
[2] Zhang W, Liu Y. Machine learning screening of hole transport materials. 出处未标明, 年份未标明.
[3] Doe J. Flexible perovskite devices. 题录级条目，未读全文.
"""

SOURCE_MAP = {"1": "S1", "2": "S2", "3": None}

CONTRIBUTION_MAP = """# 贡献对照表

| 贡献编号 | 贡献表述 | 稿件位置 | 对应证据 | 证据类型 | 状态 |
|---|---|---|---|---|---|
| C1 | 提出面向湿热场景的钝化评估流程 | §3 | 证据卡 S0：表 1 [S0 p.1] | 实验 | 已核对 |
| C2 | 将筛选模型扩展至聚合物材料 | §3 | 证据卡 S0：图 2 | 图表 | 已核对 |

## 研究空白 ↔ 贡献对应

| 空白编号 | 空白表述 | 推导依据 | 对应贡献 |
|---|---|---|---|
| G1 | 湿热稳定性未评估 | S1 作者自述局限 | C1 |
| G2 | 聚合物体系未覆盖 | S2 作者自述局限 | C2 |
"""


def write_pages(pages_dir):
    os.makedirs(pages_dir, exist_ok=True)
    for sid, text in (("S1", S1_TEXT), ("S2", S2_TEXT)):
        doc = {"source": "%s.pdf" % sid, "extractor": "fixture",
               "n_pages": 1, "total_chars": len(text), "low_text_pages": [],
               "pages": [{"page": 1, "chars": len(text), "text": text}]}
        with open(os.path.join(pages_dir, "%s.json" % sid), "w",
                  encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, indent=1)
    return pages_dir


def build_case(root, variant="correct"):
    """在 root 下生成完整案例目录；返回各文件路径 dict。

    variant:
      correct          全部检查应通过
      mis_hung         论断引用 [2] 但挂 S1 的引文与锚点（错挂，应失败）
      wrong_page       锚点页码错误（应失败）
      unlabeled_meta   题录级引用未标注（应失败）
      gap_no_support   研究空白论断无任何引用（应失败）
      contrib_no_evidence  贡献行无图表/实验/锚点证据指针（应失败）
    """
    root = str(root)
    pages_dir = write_pages(os.path.join(root, "pages"))
    draft = CHECK_DRAFT
    cmap = CONTRIBUTION_MAP

    if variant == "mis_hung":
        draft = draft.replace(
            '机器学习筛选显著降低空穴传输材料成本[2]，具体为｜引文："Machine learning screening identifies hole transport materials with 40% lower cost" [S2 p.1]。',
            '机器学习筛选可将认证效率提升至 25.7%[2]，具体为｜引文："Interface passivation reduces non-radiative recombination and raises certified efficiency to 25.7%" [S1 p.1]。')
    elif variant == "wrong_page":
        draft = draft.replace("[S1 p.1]。\n机器学习",
                              "[S1 p.2]。\n机器学习", 1)
    elif variant == "unlabeled_meta":
        draft = draft.replace("柔性器件方向另有活跃工作[3]（题录级，未读全文），仅作脉络说明。",
                              "柔性器件方向另有活跃工作[3]，已证明可规模化。")
    elif variant == "gap_no_support":
        draft = draft.replace(
            "已有钝化研究尚未评估湿热稳定性[1]，作者自述",
            "柔性封装的长寿命问题尚未解决。\n已有钝化研究尚未评估湿热稳定性[1]，作者自述")
    elif variant == "contrib_no_evidence":
        cmap = cmap.replace("证据卡 S0：表 1 [S0 p.1]", "实验细节待补")

    paths = {
        "manuscript": os.path.join(root, "check-draft.md"),
        "pages_dir": pages_dir,
        "source_map": os.path.join(root, "citation-sources.json"),
        "cmap": os.path.join(root, "contribution-map.md"),
        "report": os.path.join(root, "citation-report.json"),
    }
    with open(paths["manuscript"], "w", encoding="utf-8") as fh:
        fh.write(draft)
    with open(paths["cmap"], "w", encoding="utf-8") as fh:
        fh.write(cmap)
    with open(paths["source_map"], "w", encoding="utf-8") as fh:
        json.dump(SOURCE_MAP, fh, ensure_ascii=False)
    return paths


def make_pdf_via_matplotlib(pdf_path, text):
    """生成带真实文本层的单页 PDF（供 extract_pages 端到端抽查）。"""
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.pyplot as plt
    with PdfPages(pdf_path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.1, 0.9, text, fontsize=10, va="top", wrap=True)
        pdf.savefig(fig)
        plt.close(fig)
    return pdf_path
