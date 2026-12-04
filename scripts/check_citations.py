# -*- coding: utf-8 -*-
"""check_citations.py - Machine checks for an introduction/related-work draft.

Usage:
  python check_citations.py <manuscript.md> <pages_dir> [bib_dir] [contribution-map.md]

Checks:
 1. Quote anchors: ｜引文："exact text" [S3 p.5]  -> quote must appear verbatim
    (whitespace/hyphen/case-normalized) on the cited page range of
    <pages_dir>/S3.json produced by extract_pages.py. Additionally every
    numeric token in the quote (number with optional sign, decimal point,
    comparator, or thousands separator) must appear identically on the cited
    page: a sign flip (-25 vs +25), a shifted decimal (3.5 vs 35), or a
    flipped comparator (<80% vs >80%) is a violation even when the loose
    normalized text matches.
 2. Numeric citations [1], [1,2], [1-3] <-> numbered bibliography entries in
    the manuscript's 参考文献/References section: every cited number has an
    entry and every entry is cited.
 3. Author-year citations (only when no numbered bibliography exists):
    "(Wang et al., 2023)" -> some bibliography line contains surname+year.
 4. Contribution IDs C1..Cn: if contribution-map.md is given, the ID sets in
    manuscript and map must be identical; every contribution row must carry
    an evidence pointer (figure/table/experiment of this study or an anchor),
    and every gap row must name its supporting source ids.
 5. Gap support: inside a 研究空白/研究缺口/Research Gap section, a gap claim
    (尚未/缺乏/remains/lacks/...) without any citation or anchor is a
    violation -- gaps must be derivable from cited sources.
Exit: 0 all checks pass; 1 violations found; 2 usage/io error.
Anchors [S3 p.5] and citation brackets [1] are distinguished by content:
anchors carry a source id and 'p.', citations are digits only.
"""
import argparse
from decimal import Decimal
import json
import os
import re
import sys
from pathlib import Path

QUOTE = re.compile(r"[｜|]\s*(?:引文|quote)\s*[:：]\s*[\"“](.+?)[\"”]")
ANCHOR = re.compile(r"\[(S\d+)\s+p\.(\d+)(?:\s*[-–]\s*(\d+))?\]")
NUMCITE = re.compile(r"\[(\d{1,3}(?:\s*[-–—,，]\s*\d{1,3})*)\](?!\(|:)")
BIB_HEAD = re.compile(r"^#{1,6}\s*(参考文献|References|REFERENCES|Bibliography)\s*$", re.I)
ANY_HEAD = re.compile(r"^#{1,6}\s+\S")
BIB_NUM = re.compile(r"^\s*\[?(\d{1,3})[\]\.\)]\s+\S")
AUTHYEAR = re.compile(r"[（(]([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?| 等)?)[,，]?\s*((?:19|20)\d{2}[a-z]?)[）)]")
CONTRIB = re.compile(r"\bC(\d{1,2})\b")
GAP_HEAD = re.compile(r"研究空白|研究缺口|research gaps?", re.I)
GAP_CLAIM = re.compile(
    r"尚未|尚无|缺乏|缺少|仍未|未见|有待|尚不|无人研究|从未有研究|没有任何研究"
    r"|remains? (?:unresolved|open|unclear|unaddressed)"
    r"|lack(?:s|ing)?(?: of)?|few studies|no existing"
    r"|not been (?:evaluated|addressed|studied)|\bno (?:prior )?(?:study|studies)\b|\bnever been studied\b", re.I)
EVIDENCE_PTR = re.compile(
    r"\[S\d+\s+p\.\d|图\s*\d|表\s*\d|Fig(?:ure)?\.?\s*\d|Table\s*\d"
    r"|实验\s*\d|Experiment\s*\d", re.I)


def norm(s):
    return re.sub(r"[^0-9a-z一-鿿]", "", s.lower())


# Numeric token: optional comparator, optional sign, digits with optional
# thousands separators and optional decimal part. Signs are kept so that a
# quote dropping or flipping a minus/plus is caught; both ASCII and Unicode
# minus/dash variants are accepted and canonicalized below.
NUMTOKEN = re.compile(
    r"(?:[<>=≤≥~≈]+\s*)?[+\-−–—]?\d+(?:,\d{3})*(?:\.\d+)?"
)
CLAIM_QUANTITY = re.compile(
    r"(?<![A-Za-z\d.])(?P<op>[<>]=?|[≤≥≈~]|至少|至多|不超过|不低于|低于|高于|"
    r"(?i:at least|at most|less than|greater than))?\s*"
    r"(?P<value>[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*)"
    r"(?P<unit>[%％‰]|(?i:percent)|MPa|GPa|kPa|mPa|Pa|°C|℃|mV|mg|kg|mm|cm|nm)(?![A-Za-z])"
)
CLAIM_OPERATORS = {"≤": "<=", "≥": ">=", "~": "≈", "至少": ">=", "不低于": ">=", "至多": "<=",
                   "不超过": "<=", "低于": "<", "高于": ">", "at least": ">=", "at most": "<=",
                   "less than": "<", "greater than": ">"}


def claim_quantities(text):
    for match in CLAIM_QUANTITY.finditer(text):
        operator = (match["op"] or "").casefold()
        unit = match["unit"]
        canonical_unit = "°C" if unit == "℃" else ("%" if unit.casefold() in {"％", "percent"} else unit)
        value = Decimal(match["value"].replace("−", "-").replace(",", ""))
        yield (CLAIM_OPERATORS.get(operator, operator), value, canonical_unit), match[0].strip()


def numeric_tokens(text):
    """Canonical numeric tokens of `text`, preserving sign/comparator/decimal."""
    toks = []
    for m in NUMTOKEN.finditer(text):
        tok = re.sub(r"\s+", "", m.group(0))
        tok = tok.replace("−", "-").replace("–", "-").replace("—", "-")
        tok = tok.replace("≤", "<=").replace("≥", ">=").replace("~", "≈")
        toks.append(tok.replace(",", ""))
    return toks


def evidence_key(text):
    """Keep each number in its original location within loosely matched prose."""
    pieces = []
    previous = 0
    for match in NUMTOKEN.finditer(text):
        pieces.extend((norm(text[previous:match.start()]), "|" + numeric_tokens(match[0])[0] + "|"))
        previous = match.end()
    pieces.append(norm(text[previous:]))
    return "".join(pieces)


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
            store[sid] = {
                p["page"]: {"norm": norm(p["text"]), "key": evidence_key(p["text"])}
                for p in doc.get("pages", [])
            }
        except (OSError, ValueError):
            pass
    return store


def expand_numcite(body):
    nums = set()
    for part in re.split(r"\s*[,，]\s*", body):
        m = re.match(r"^(\d+)\s*[-–—]\s*(\d+)$", part)
        if m:
            nums.update(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.strip().isdigit():
            nums.add(int(part))
    return nums


def citation_keys(line):
    keys = {str(n) for marker in NUMCITE.finditer(line) for n in expand_numcite(marker[1])}
    keys.update(f"{m[1].split()[0].casefold()} {m[2].casefold()}" for m in AUTHYEAR.finditer(line))
    return keys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript")
    parser.add_argument("pages_dir")
    parser.add_argument("bib_dir", nargs="?", help="legacy path for the draft bibliography")
    parser.add_argument("contribution_map", nargs="?")
    parser.add_argument("--source-map", type=Path, help="citation keys mapped to source IDs or null for metadata-only")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    ms_path, pages_dir, cmap_path = args.manuscript, args.pages_dir, args.contribution_map
    try:
        with open(ms_path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
        source_map = (json.loads(args.source_map.read_text(encoding="utf-8-sig"))
                      if args.source_map else None)
        if args.source_map and (not isinstance(source_map, dict) or any(
                value is not None and (not isinstance(value, str) or not re.fullmatch(r"S\d+", value))
                for value in source_map.values())):
            raise ValueError("source map values must be S-number IDs or null")
    except (OSError, ValueError) as e:
        print("ERROR: cannot read manuscript: %s" % e)
        sys.exit(2)

    problems, notes = [], []
    pages = load_pages(pages_dir)

    bib_entries, bib_raw, body = {}, [], []
    in_bib = False
    for ln, line in enumerate(lines, 1):
        if BIB_HEAD.match(line):
            in_bib = True
            continue
        if in_bib and ANY_HEAD.match(line):
            in_bib = False
        if not in_bib:
            body.append((ln, line))
        elif line.strip():
            bib_raw.append(line.strip())
            m = BIB_NUM.match(line)
            if m:
                number = int(m[1])
                if number in bib_entries:
                    problems.append(f"L{ln}: duplicate bibliography number [{number}]")
                bib_entries[number] = line.strip()

    # Bind each quotation to the following anchor and check the citations on that claim line.
    q_ok = q_bad = anchor_noquote = quantities_checked = 0
    verified_by_line = {}
    for ln, line in body:
        quote = None
        verified_sources = {}
        prose = ANCHOR.sub("", QUOTE.sub("", line))
        quotes = iter(QUOTE.finditer(line))
        next_quote = next(quotes, None)
        for am in ANCHOR.finditer(line):
            while next_quote is not None and next_quote.end() <= am.start():
                quote = next_quote
                next_quote = next(quotes, None)
            sid, p1 = am.group(1), int(am.group(2))
            p2 = int(am.group(3) or p1)
            if sid not in pages:
                q_bad += 1
                problems.append("L%d: anchor source %s has no pages json in %s"
                                % (ln, sid, pages_dir))
                continue
            doc = pages[sid]
            if p1 < 1 or p2 < p1 or p2 - p1 >= len(doc) or not all(pg in doc for pg in range(p1, p2 + 1)):
                q_bad += 1
                problems.append(f"L{ln}: page range p.{p1}-{p2} unavailable for {sid}")
                continue
            if quote is None:
                anchor_noquote += 1
                continue
            q = norm(quote.group(1))
            if len(q) < 8:
                q_bad += 1
                problems.append("L%d: quote too short to verify (<8 chars)" % ln)
                continue
            if any(q in doc.get(pg, {}).get("norm", "") for pg in range(p1, p2 + 1)):
                key = evidence_key(quote.group(1))
                if not any(key in doc[pg]["key"] for pg in range(p1, p2 + 1)):
                    q_bad += 1
                    problems.append(
                        "L%d: %s quote numeric mismatch on p.%d within the cited passage "
                        "(sign/decimal/comparator fidelity)" % (ln, sid, p1))
                    continue
                q_ok += 1
                verified_sources.setdefault(sid, []).append(quote.group(1))
            else:
                found = [pg for pg, t in doc.items() if q in t.get("norm", "")]
                q_bad += 1
                problems.append("L%d: %s quote %s (cited p.%d)"
                                % (ln, sid,
                                   ("MISMATCH on p.%s" % found) if found
                                   else "NOT FOUND in extracted text", p1))
        if source_map is not None:
            keys = citation_keys(prose)
            cited_full_text = set()
            for key in sorted(keys):
                if key not in source_map:
                    problems.append(f"L{ln}: citation {key} has no source-map entry")
                elif source_map[key] is None:
                    if "题录级" not in line and "metadata-only" not in line.casefold():
                        problems.append(f"L{ln}: citation {key} has only metadata; label it")
                elif source_map[key] not in verified_sources:
                    problems.append(f"L{ln}: citation {key} needs a verified quotation from {source_map[key]}")
                else:
                    cited_full_text.add(source_map[key])
            verified_by_line[ln] = cited_full_text or (set(verified_sources) if not keys else set())
            if cited_full_text:
                evidence_quantities = {value for sid in cited_full_text for excerpt in verified_sources[sid]
                                       for value, _ in claim_quantities(excerpt)}
                for value, raw in claim_quantities(AUTHYEAR.sub("", NUMCITE.sub("", prose))):
                    quantities_checked += 1
                    if value not in evidence_quantities:
                        problems.append(f"L{ln}: claim quantity {raw!r} missing from verified quotations of cited sources")
    print("quote anchors verified: %d; problematic: %d; anchors without quote: %d"
          % (q_ok, q_bad, anchor_noquote))

    # ---- 2/3. citation <-> bibliography ----
    cited_nums = set()
    authyear = []
    for ln, line in body:
        line = QUOTE.sub("", line)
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
    elif bib_raw and authyear and not cited_nums:
        ay_bad = 0
        for ln, surname, year in authyear:
            last_name = re.escape(surname.split()[0])
            if not any(re.search(rf"\b{last_name}\b", entry, re.I)
                       and re.search(rf"\b{re.escape(year)}\b", entry, re.I) for entry in bib_raw):
                ay_bad += 1
                problems.append("L%d: author-year citation (%s, %s) has no "
                                "matching bibliography line" % (ln, surname, year))
        print("author-year citations checked: %d; unmatched: %d"
              % (len(authyear), ay_bad))
    else:
        if cited_nums or authyear:
            problems.append("citations present but no bibliography section found")
        print("no bibliography section detected; citation cross-check skipped")

    # ---- 4. contribution IDs + map evidence pointers / gap sources ----
    ms_ids = {"C%s" % n for n in CONTRIB.findall("\n".join(line for _, line in body))}
    if cmap_path:
        try:
            with open(cmap_path, encoding="utf-8") as f:
                cmap_lines = f.read().splitlines()
            cm_ids = {"C%s" % n for n in
                      CONTRIB.findall("\n".join(cmap_lines))}
            only_ms = sorted(ms_ids - cm_ids)
            only_cm = sorted(cm_ids - ms_ids)
            for c in only_ms:
                problems.append("contribution %s in manuscript but not in map" % c)
            for c in only_cm:
                problems.append("contribution %s in map but not in manuscript" % c)
            print("contribution IDs: manuscript=%d map=%d mismatched=%d"
                  % (len(ms_ids), len(cm_ids), len(only_ms) + len(only_cm)))
            for ln, line in enumerate(cmap_lines, 1):
                crow = re.match(r"^\s*\|\s*(C\d{1,2})\b", line)
                if crow and not EVIDENCE_PTR.search(line):
                    problems.append(
                        "contribution %s (map L%d) has no evidence pointer "
                        "(figure/table/experiment of this study or anchor)"
                        % (crow.group(1), ln))
                grow = re.match(r"^\s*\|\s*(G\d{1,2})\b", line)
                if grow and not re.search(r"\bS\d+\b", line):
                    problems.append(
                        "gap %s (map L%d) names no supporting source id (S?)"
                        % (grow.group(1), ln))
        except OSError as e:
            problems.append("cannot read contribution map: %s" % e)
    else:
        print("contribution IDs in manuscript: %s (no map file given)"
              % (sorted(ms_ids) or "none"))

    # ---- 5. gap claims must cite supporting sources ----
    in_gap = False
    for ln, line in body:
        if ANY_HEAD.match(line):
            in_gap = bool(GAP_HEAD.search(line))
            continue
        if not in_gap or not line.strip():
            continue
        if not GAP_CLAIM.search(QUOTE.sub("", line)):
            continue
        if not (NUMCITE.search(line) or ANCHOR.search(line) or AUTHYEAR.search(line)):
            problems.append(
                "L%d: gap claim has no supporting citation" % ln)
        elif source_map is not None and not verified_by_line.get(ln):
            problems.append(f"L{ln}: gap claim needs verified full-text evidence")
        if source_map is not None:
            gap = ANCHOR.sub("", QUOTE.sub("", line))
            blanket = re.search(r"无人研究|从未有研究|尚无任何研究|没有任何研究|\bno (?:prior )?(?:study|studies)\b|\bnever been studied\b", gap, re.I)
            scoped = re.search(r"所审|所引|本次检索|检索范围|本综述覆盖|在这些研究中|\b(?:in|among|within) (?:the|these|our) (?:reviewed|cited|included|search)\b", gap, re.I)
            if blanket and not scoped:
                problems.append(f"L{ln}: categorical research gap needs an explicit reviewed scope")

    for p in problems:
        print("VIOLATION: " + p)
    for n in notes:
        print("NOTE: " + n)
    print("RESULT: %s (%d violations, %d notes)"
          % ("PASS" if not problems else "FAIL", len(problems), len(notes)))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({"passed": not problems, "violations": problems, "notes": notes,
                                           "verified_anchors": q_ok, "source_binding_checked": source_map is not None,
                                           "claim_quantities_checked": quantities_checked},
                                          ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
