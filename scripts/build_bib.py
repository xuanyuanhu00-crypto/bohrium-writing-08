# -*- coding: utf-8 -*-
"""build_bib.py - Cut the reference section out of extracted pages and split
it into raw entry drafts for the agent to verify into bibliography records.

Usage: python build_bib.py <pages.json> <out.bib.json>
Output: {"source":..., "ref_start_page":int|null, "entries":[{"idx","page","raw"}]}
Entry splitting is heuristic (numbered [n] / n. / n) lines); the agent MUST
verify boundaries and metadata against the actual text. Entries here are
drafts, never confirmed metadata.
Exit: 0 ok (possibly zero entries); 2 usage/io error.
"""
import json, os, re, sys

REF_HEAD = re.compile(
    r"^\s*(参考文献|参\s*考\s*文\s*献|References|REFERENCES|Bibliography|"
    r"R\s*E\s*F\s*E\s*R\s*E\s*N\s*C\s*E\s*S)\s*$")
# entry start: [1] / 1. / 1) / [Author2020]-style keys are left to the agent
ENTRY_START = re.compile(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.\)]\s)\s*\S")


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    pages_path, out = sys.argv[1], sys.argv[2]
    try:
        with open(pages_path, encoding="utf-8-sig") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        print("ERROR: cannot read pages.json: %s" % e)
        sys.exit(2)

    ref_page = None
    ref_lines = []
    for rec in doc.get("pages", []):
        for line in rec["text"].splitlines():
            if ref_page is None and REF_HEAD.match(line):
                ref_page = rec["page"]
                continue
            if ref_page is not None:
                # stop at common post-reference headings
                if re.match(r"^\s*(Appendix|APPENDIX|附录|Acknowledg|致谢)\b", line):
                    break
                ref_lines.append((rec["page"], line))
        else:
            continue
        break

    entries = []
    cur = None
    for page, line in ref_lines:
        m = ENTRY_START.match(line)
        if m:
            if cur:
                entries.append(cur)
            cur = {"idx": int(m.group(1) or m.group(2)),
                   "page": page, "raw": line.strip()}
        elif cur and line.strip():
            cur["raw"] += " " + line.strip()
    if cur:
        entries.append(cur)

    result = {
        "source": doc.get("source"),
        "ref_start_page": ref_page,
        "n_entries": len(entries),
        "entries": entries,
        "note": "DRAFT: heuristic split; verify boundaries and metadata "
                "against extracted text before citing.",
    }
    outdir = os.path.dirname(os.path.abspath(out))
    if outdir and not os.path.isdir(outdir):
        os.makedirs(outdir)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    if ref_page is None:
        print("OK: no reference section heading found; entries=0")
    else:
        print("OK: ref_start_page=%d entries=%d (draft, needs verification)"
              % (ref_page, len(entries)))


if __name__ == "__main__":
    main()
