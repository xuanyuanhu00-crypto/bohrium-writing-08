# -*- coding: utf-8 -*-
"""writing-08 回归：引言与相关工作引用机检。

验收点（对应任务）：
  * 正确案例可交付：引用—文献同步、逐字引文核验、题录级标注、
    研究空白有支撑、贡献有证据指针，退出码 0；
  * 错挂引用：引文内容在语料中能找到，但挂错文献（论断引 [2] 却挂
    S1 的引文），检查必须失败；
  * 页锚点错误、题录级未标注、研究空白无支撑、贡献无证据指针，
    均为反例，退出码 1。

运行：python -m pytest tests/ -v   （仅依赖标准库；端到端提取测试
额外需要 matplotlib + pdftotext/pypdf，缺失时自动跳过）
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, HERE)

from w08_fixture import build_case, make_pdf_via_matplotlib  # noqa: E402


def run_check(paths):
    cmd = [sys.executable, os.path.join(SCRIPTS, "check_citations.py"),
           paths["manuscript"], paths["pages_dir"], ".", paths["cmap"],
           "--source-map", paths["source_map"], "--report", paths["report"]]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    report = None
    if os.path.isfile(paths["report"]):
        with open(paths["report"], encoding="utf-8") as fh:
            report = json.load(fh)
    return proc, report


def test_correct_case_passes(tmp_path):
    proc, rep = run_check(build_case(tmp_path, "correct"))
    assert proc.returncode == 0, proc.stdout
    assert rep["passed"] is True
    assert rep["source_binding_checked"] is True


def test_gap_with_same_verified_quote_is_rejected_only_if_scope_is_unbounded(tmp_path):
    from pathlib import Path

    paths = build_case(tmp_path, "correct")
    manuscript = Path(paths["manuscript"])
    original = manuscript.read_text(encoding="utf-8")
    start = original.index("## 2 研究空白")
    end = original.index("\n## ", start + 4)
    gap = original[start:end]
    changed = gap.replace("尚未", "尚无任何研究")
    assert changed != gap
    for clause, expected in (("尚无任何研究", 1), ("在所审文献中尚无任何研究", 0)):
        manuscript.write_text(original[:start] + changed.replace("尚无任何研究", clause) + original[end:],
                              encoding="utf-8")
        proc, report = run_check(paths)
        assert proc.returncode == expected, report
    assert report["verified_anchors"] > 0


def test_correct_quote_does_not_validate_a_wrong_manuscript_quantity(tmp_path):
    from pathlib import Path

    paths = build_case(tmp_path, "correct")
    draft = Path(paths["manuscript"])
    source = draft.read_text(encoding="utf-8")
    draft.write_text(source.replace("显著降低空穴传输材料成本[2]", "将空穴传输材料成本降低 25.7%[2]"),
                     encoding="utf-8")
    proc, report = run_check(paths)
    assert proc.returncode == 1
    assert any("claim quantity '25.7%'" in issue for issue in report["violations"])
    draft.write_text(source.replace("显著降低空穴传输材料成本[2]", "将空穴传输材料成本降低 40.0%[2]"),
                     encoding="utf-8")
    proc, report = run_check(paths)
    assert proc.returncode == 0, report
    assert report["claim_quantities_checked"] == 1


def test_metadata_only_record_cannot_support_a_research_gap(tmp_path):
    from pathlib import Path

    paths = build_case(tmp_path, "correct")
    draft = Path(paths["manuscript"])
    source = draft.read_text(encoding="utf-8")
    draft.write_text(source.replace("## 2 研究空白\n", "## 2 研究空白\n\n柔性器件尚未采用该方法[3]（题录级）。\n"),
                     encoding="utf-8")
    proc, report = run_check(paths)
    assert proc.returncode == 1
    assert any("gap claim needs verified full-text evidence" in issue for issue in report["violations"])


def test_mis_hung_citation_fails(tmp_path):
    """引文找得到、页锚点也对得上，但挂错文献 -> 必须失败。"""
    proc, rep = run_check(build_case(tmp_path, "mis_hung"))
    assert proc.returncode == 1
    assert any("needs a verified quotation from S2" in v
               for v in rep["violations"]), rep["violations"]


def test_wrong_page_anchor_fails(tmp_path):
    proc, rep = run_check(build_case(tmp_path, "wrong_page"))
    assert proc.returncode == 1
    assert any("page range p.2" in v for v in rep["violations"]), \
        rep["violations"]


def test_metadata_only_citation_must_be_labeled(tmp_path):
    proc, rep = run_check(build_case(tmp_path, "unlabeled_meta"))
    assert proc.returncode == 1
    assert any("has only metadata; label it" in v
               for v in rep["violations"]), rep["violations"]


def test_gap_claim_without_support_fails(tmp_path):
    proc, rep = run_check(build_case(tmp_path, "gap_no_support"))
    assert proc.returncode == 1
    assert any("gap claim has no supporting citation" in v
               for v in rep["violations"]), rep["violations"]


def test_contribution_without_evidence_pointer_fails(tmp_path):
    proc, rep = run_check(build_case(tmp_path, "contrib_no_evidence"))
    assert proc.returncode == 1
    assert any("has no evidence pointer" in v
               for v in rep["violations"]), rep["violations"]


# ---------- 引文数字保真（正负号/小数点/比较符） ----------

def _write_quote_case(tmp_path, source_text, quote_text, page=1):
    """最小引文案例：单页来源 + 一行带页锚点的引文。"""
    tmp_path.mkdir(parents=True, exist_ok=True)
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir(exist_ok=True)
    (pages_dir / "S9.json").write_text(
        json.dumps({"source": "S9.pdf", "n_pages": 1,
                    "pages": [{"page": page, "chars": len(source_text), "text": source_text}]},
                   ensure_ascii=False),
        encoding="utf-8")
    draft = tmp_path / "draft.md"
    draft.write_text(f"一段论断。\n｜引文：\"{quote_text}\" [S9 p.{page}]\n", encoding="utf-8")
    return draft, str(pages_dir)


def _run_quote_check(tmp_path, source_text, quote_text):
    draft, pages_dir = _write_quote_case(tmp_path, source_text, quote_text)
    return subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, "check_citations.py"),
         str(draft), pages_dir], capture_output=True, text=True)


def test_sign_flip_in_quote_fails(tmp_path):
    proc = _run_quote_check(
        tmp_path,
        "The reaction temperature was -25 degrees Celsius and stayed stable.",
        "The reaction temperature was +25 degrees Celsius.")
    assert proc.returncode == 1, proc.stdout
    assert "numeric mismatch" in proc.stdout


def test_dropped_sign_in_quote_fails(tmp_path):
    proc = _run_quote_check(
        tmp_path,
        "The reaction temperature was -25 degrees Celsius and stayed stable.",
        "The reaction temperature was 25 degrees Celsius.")
    assert proc.returncode == 1, proc.stdout
    assert "numeric mismatch" in proc.stdout


def test_decimal_shift_in_quote_fails(tmp_path):
    proc = _run_quote_check(
        tmp_path, "The yield reached 3.5% under standard conditions.",
        "The yield reached 35 %.")
    assert proc.returncode == 1, proc.stdout
    assert "numeric mismatch" in proc.stdout


def test_comparator_flip_in_quote_fails(tmp_path):
    proc = _run_quote_check(
        tmp_path, "Retention was <80% after 500 cycles at 45 C.",
        "Retention was >80% after 500 cycles.")
    assert proc.returncode == 1, proc.stdout
    assert "numeric mismatch" in proc.stdout


def test_numeric_tolerance_whitespace_and_unicode_minus_passes(tmp_path):
    # 空格差异（3.5% vs 3.5 %）与 Unicode 负号（−25 vs -25）应通过
    proc = _run_quote_check(
        tmp_path / "ws", "The yield reached 3.5% under standard conditions.",
        "The yield reached 3.5 %.")
    assert proc.returncode == 0, proc.stdout
    proc = _run_quote_check(
        tmp_path / "uminus", "Onset at −25 °C was observed in three runs.",
        "Onset at -25 °C was observed.")
    assert proc.returncode == 0, proc.stdout


def test_dangling_numeric_citation_fails(tmp_path):
    paths = build_case(tmp_path, "correct")
    with open(paths["manuscript"], encoding="utf-8") as fh:
        text = fh.read()
    text = text.replace("仅作脉络说明。", "另见早期工作[9]。")
    with open(paths["manuscript"], "w", encoding="utf-8") as fh:
        fh.write(text)
    proc, rep = run_check(paths)
    assert proc.returncode == 1
    assert any("[9] has no bibliography entry" in v
               for v in rep["violations"]), rep["violations"]


# ---------- extract_pages 端到端抽查（真实 PDF） ----------

def _pdf_stack_available():
    if not (shutil.which("pdftotext")):
        try:
            import pypdf  # noqa: F401
        except ImportError:
            try:
                import PyPDF2  # noqa: F401
            except ImportError:
                return False
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


@pytest.mark.skipif(not _pdf_stack_available(),
                    reason="需要 matplotlib 与 pdftotext/pypdf")
def test_extract_pages_roundtrip_real_pdf(tmp_path):
    from w08_fixture import S1_TEXT
    pdf = make_pdf_via_matplotlib(str(tmp_path / "S1.pdf"), S1_TEXT[:400])
    out = tmp_path / "S1.json"
    proc = subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, "extract_pages.py"),
         pdf, str(out)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["n_pages"] >= 1
    assert "Interface passivation" in doc["pages"][0]["text"]
