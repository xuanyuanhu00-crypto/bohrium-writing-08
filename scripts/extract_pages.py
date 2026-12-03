# -*- coding: utf-8 -*-
"""extract_pages.py - Extract PDF text page by page into JSON.

Usage: python extract_pages.py <input.pdf> <output.json>
Exit: 0 ok; 2 cannot extract (missing tool / encrypted / no text layer).
Stdlib only; prefers external pdftotext (via temp file, no pipes),
falls back to pypdf/PyPDF2 if installed.
"""
import json, os, shutil, subprocess, sys, tempfile


def extract_with_pdftotext(pdf):
    exe = shutil.which("pdftotext")
    if not exe:
        return None, "pdftotext not found"
    fd, tmp = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    try:
        r = subprocess.run([exe, "-layout", pdf, tmp],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=300)
        if r.returncode != 0:
            return None, "pdftotext rc=%d" % r.returncode
        with open(tmp, "r", encoding="utf-8", errors="replace") as f:
            return f.read(), "pdftotext"
    except Exception as e:
        return None, "pdftotext failed: %s" % e
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def extract_with_pypdf(pdf):
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader
        except ImportError:
            return None, "no pypdf"
    try:
        rd = PdfReader(pdf)
        if rd.is_encrypted:
            try:
                rd.decrypt("")
            except Exception:
                return None, "encrypted"
        return "\f".join((p.extract_text() or "") for p in rd.pages), "pypdf"
    except Exception as e:
        return None, "pypdf failed: %s" % e


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    pdf, out = sys.argv[1], sys.argv[2]
    if not os.path.isfile(pdf):
        print("ERROR: file not found: %s" % pdf)
        sys.exit(2)
    text, how = extract_with_pdftotext(pdf)
    if text is None:
        text, how = extract_with_pypdf(pdf)
    if text is None:
        print("ERROR: no working extractor (%s)" % how)
        sys.exit(2)
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    recs, low = [], []
    for i, t in enumerate(pages, 1):
        n = len(t.strip())
        if n < 100:
            low.append(i)
        recs.append({"page": i, "chars": n, "text": t})
    doc = {
        "source": os.path.basename(pdf),
        "extractor": how,
        "n_pages": len(recs),
        "total_chars": sum(r["chars"] for r in recs),
        "low_text_pages": low,
        "pages": recs,
    }
    outdir = os.path.dirname(os.path.abspath(out))
    if outdir and not os.path.isdir(outdir):
        os.makedirs(outdir)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    warn = ""
    if len(low) > max(1, len(recs) // 3):
        warn = " WARNING: many low-text pages -> possible scanned PDF, OCR required"
    print("OK extractor=%s pages=%d chars=%d low_text_pages=%s%s"
          % (how, len(recs), doc["total_chars"], low or "none", warn))


if __name__ == "__main__":
    main()
