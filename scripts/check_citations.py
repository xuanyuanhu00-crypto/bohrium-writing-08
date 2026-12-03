# -*- coding: utf-8 -*-
"""check_citations.py - Machine checks for an introduction/related-work draft.

Usage:
  python check_citations.py <manuscript.md> <pages_dir> [bib_dir] [contribution-map.md]

Checks:
 1. Quote anchors: ｜引文："exact text" [S3 p.5]  -> quote must appear verbatim
    (whitespace/hyphen/case-normalized) on the cited page range of
    <pages_dir>/S3.json produced by extract_pages.py.
 2. Numeric citations [1], [1,2], [1-3] <-> numbered bibliography entries in
    the manuscript's 参考文献/References section: every cited number has an
    entry and every entry is cited.
 3. Author-year citations (only when no numbered bibliography exists):
    "(Wang et al., 2023)" -> some bibliography line contains surname+year.
 4. Contribution IDs C1..Cn: if contribution-map.md is given, the ID sets in
    manuscript and map must be identical.
Exit: 0 all checks pass; 1 violations found; 2 usage/io error.
Anchors [S3 p.5] and citation brackets [1] are distinguished by content:
anchors carry a source id and 'p.', citations are digits only.
"""
import json, os, re, sys

QUOTE = re.compile(r"｜(?:引文|quote)：[\"“](.+?)[\"”]")
ANCHOR = re.compile(r"\[(S\d+)\s+p\.(\d+)(?:\s*[-–]\s*(\d+))?\]")
NUMCITE = re.compile(r"\[(\d{1,3}(?:\s*[-–,]\s*\d{1,3})*)\]")
BIB_HEAD = re.compile(r"^#{1,6}\s*(参考文献|References|REFERENCES|Bibliography)\s*$", re.I)
ANY_HEAD = re.compile(r"^#{1,6}\s+\S")
BIB_NUM = re.compile(r"^\s*\[?(\d{1,3})[\]\.\)]\s+\S")
AUTHYEAR = re.compile(r"[（(]([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?| 等)?)[,，]?\s*((?:19|20)\d{2})[a-z]?[）)]")
CONTRIB = re.compile(r"\bC(\d{1,2})\b")


def norm(s):
    return re.sub(r"[^0-9a-z一-鿿]", "", s.lower())


def load_pages(pages_dir):
    store = {}
    if not os.path.isdir(pages_dir):
        return store
    for fn in os.listdir(pages_dir):
        if not fn.endswith(".json"):
            continue
        sid = fn[:-5]
        try:
            with open(os.path.join(pages_dir, fn), encoding="utf-8-sig") as f:
                doc = json.load(f)
            store[sid] = {p["page"]: norm(p["text"]) for p in doc.get("pages", [])}
        except (OSError, ValueError):
            pass
    return store


def expand_numcite(body):
    nums = set()
    for part in re.split(r"\s*,\s*", body):
        m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part)
        if m:
            nums.update(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.strip().isdigit():
            nums.add(int(part))
    return nums


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    ms_path, pages_dir = sys.argv[1], sys.argv[2]
    bib_dir = sys.argv[3] if len(sys.argv) > 3 else None
    cmap_path = sys.argv[4] if len(sys.argv) > 4 else None
    try:
        with open(ms_path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        print("ERROR: cannot read manuscript: %s" % e)
        sys.exit(2)

    problems, notes = [], []
    pages = load_pages(pages_dir)

    # ---- 1. quote anchors ----
    q_ok = q_bad = anchor_noquote = 0
    for ln, line in enumerate(lines, 1):
        qm = QUOTE.search(line)
        for am in ANCHOR.finditer(line):
            sid, p1 = am.group(1), int(am.group(2))
            p2 = int(am.group(3) or p1)
            if sid not in pages:
                q_bad += 1
                problems.append("L%d: anchor source %s has no pages json in %s"
                                % (ln, sid, pages_dir))
                continue
            if not qm:
                anchor_noquote += 1
                continue
            q = norm(qm.group(1))
            if len(q) < 8:
                q_bad += 1
                problems.append("L%d: quote too short to verify (<8 chars)" % ln)
                continue
            doc = pages[sid]
            if p1 < 1 or p2 > max(doc) or p2 < p1:
                q_bad += 1
                problems.append("L%d: page range p.%d-%d outside %s (1-%d)"
                                % (ln, p1, p2, sid, max(doc)))
                continue
            if any(q in doc.get(pg, "") for pg in range(p1, p2 + 1)):
                q_ok += 1
            else:
                found = [pg for pg, t in doc.items() if q in t]
                q_bad += 1
                problems.append("L%d: %s quote %s (cited p.%d)"
                                % (ln, sid,
                                   ("MISMATCH on p.%s" % found) if found
                                   else "NOT FOUND in extracted text", p1))
    print("quote anchors verified: %d; problematic: %d; anchors without quote: %d"
          % (q_ok, q_bad, anchor_noquote))

    # ---- bibliography section ----
    bib_entries = {}   # number -> line text
    bib_raw = []       # all bib lines (for author-year mode)
    in_bib = False
    for line in lines:
        if BIB_HEAD.match(line):
            in_bib = True
            continue
        if in_bib and ANY_HEAD.match(line):
            in_bib = False
        if in_bib and line.strip():
            bib_raw.append(line.strip())
            m = BIB_NUM.match(line)
            if m:
                bib_entries[int(m.group(1))] = line.strip()

    # ---- 2/3. citation <-> bibliography ----
    cited_nums = set()
    authyear = []
    for ln, line in enumerate(lines, 1):
        if in_bib:
            pass
        for m in NUMCITE.finditer(line):
            cited_nums.update(expand_numcite(m.group(1)))
        for m in AUTHYEAR.finditer(line):
            authyear.append((ln, m.group(1), m.group(2)))

    if bib_entries:
        missing = sorted(cited_nums - set(bib_entries))
        uncited = sorted(set(bib_entries) - cited_nums)
        for n in missing:
            problems.append("citation [%d] has no bibliography entry" % n)
        for n in uncited:
            notes.append("bibliography entry [%d] never cited in text" % n)
        print("numeric citations: %d distinct; bibliography entries: %d; "
              "missing entries: %d; uncited entries: %d"
              % (len(cited_nums), len(bib_entries), len(missing), len(uncited)))
    elif bib_raw and authyear:
        joined = norm(" ".join(bib_raw))
        ay_bad = 0
        for ln, surname, year in authyear:
            key = norm(surname.split()[0]) + year
            if key not in joined:
                ay_bad += 1
                problems.append("L%d: author-year citation (%s, %s) has no "
                                "matching bibliography line" % (ln, surname, year))
        print("author-year citations checked: %d; unmatched: %d"
              % (len(authyear), ay_bad))
    else:
        if cited_nums or authyear:
            problems.append("citations present but no bibliography section found")
        print("no bibliography section detected; citation cross-check skipped")

    # ---- 4. contribution IDs ----
    ms_ids = {"C%s" % n for n in CONTRIB.findall("\n".join(lines))}
    if cmap_path:
        try:
            with open(cmap_path, encoding="utf-8") as f:
                cm_ids = {"C%s" % n for n in CONTRIB.findall(f.read())}
            only_ms = sorted(ms_ids - cm_ids)
            only_cm = sorted(cm_ids - ms_ids)
            for c in only_ms:
                problems.append("contribution %s in manuscript but not in map" % c)
            for c in only_cm:
                problems.append("contribution %s in map but not in manuscript" % c)
            print("contribution IDs: manuscript=%d map=%d mismatched=%d"
                  % (len(ms_ids), len(cm_ids), len(only_ms) + len(only_cm)))
        except OSError as e:
            problems.append("cannot read contribution map: %s" % e)
    else:
        print("contribution IDs in manuscript: %s (no map file given)"
              % (sorted(ms_ids) or "none"))

    for p in problems:
        print("VIOLATION: " + p)
    for n in notes:
        print("NOTE: " + n)
    print("RESULT: %s (%d violations, %d notes)"
          % ("PASS" if not problems else "FAIL", len(problems), len(notes)))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
