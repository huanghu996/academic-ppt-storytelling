#!/usr/bin/env python3
"""Deck harness: check a Beamer talk against wording, structure, maintainability,
verification and privacy rules before delivery.

Usage:
  python scripts/check_deck.py main.tex                  # source checks
  python scripts/check_deck.py main.tex --log main.log   # add build-log checks
  python scripts/check_deck.py main.tex --json report.json --strict
  python scripts/check_deck.py --privacy-scan DIR --private-terms terms.txt
  python scripts/check_deck.py --selftest

Exit code 0 = no failures (warnings allowed unless --strict), 1 = failures.
Only the standard library is used. The checks are heuristics that point a reviewer
to likely problems; they do not judge scientific content. See
references/deck-harness.md for what each check means and what stays manual.
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

DEFAULTS = {
    "lead_macros": ["lead"],
    "max_lead_chars": 36,
    "code_labels": ["Ours", "Baseline", "Harness", "TODO", "TBD", "FIXME", "XXX"],
    "filler_phrases": [
        "值得注意的是", "众所周知", "总而言之", "综上所述", "如下所示", "下一页", "推广至", "不难看出", "显而易见",
        "it is worth noting", "as shown below", "in summary", "next slide", "needless to say", "it goes without saying",
    ],
    "hedge_words": [
        "可能", "或许", "待查", "仍需", "尚未", "有待", "不一定", "暂不", "未评定", "原因待",
        "may ", "might ", "possibly", "remains to be", "not yet", "to be determined",
    ],
    "conclusion_markers": ["结论", "总结", "Conclusion", "Summary", "Takeaway"],
    "units": ["Hz", "mm", "cm", "km", "kN", "MN", "kPa", "MPa", "GPa", "kg", "℃", "°C", " s", "ms", "m²", "m³", " m", "N·m", "kN·m", "%"],
    "acronym_allow": ["PDF", "CSV", "JSON", "API", "GPU", "CPU", "URL", "HTTP", "TeX", "LaTeX", "ID", "SI", "OK",
                      "CC", "CC0", "BY", "SA", "NC", "ND", "README", "MIT", "GPL", "DOI", "ISBN"],
    "max_appendix_ratio": 0.3,
    "min_appendix_allowance": 5,
    "overfull_tolerance_pt": 1.0,
    "single_file": True,
    "private_terms": [],
}

SEVERITY_ORDER = {"fail": 0, "warn": 1, "info": 2}


@dataclass
class Finding:
    check: str
    severity: str
    frame: str
    message: str
    excerpt: str = ""


@dataclass
class Frame:
    index: int
    title: str
    body: str           # source without speaker notes and comments
    start_line: int
    end_line: int
    appendix: bool


# ---------------------------------------------------------------- parsing helpers
def strip_comments(text):
    return re.sub(r"(?<!\\)%.*", "", text)


def matching_brace(text, i):
    """text[i] == '{'; return index of the matching '}' (escapes and comments aware)."""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def remove_macro_calls(text, name):
    """Remove \\name{...} (with optional [..] options) including the braced argument."""
    out, i = [], 0
    pat = re.compile(r"\\" + name + r"(?:<[^>]*>)?(?:\[[^\]]*\])?\s*\{")
    while True:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            return "".join(out)
        out.append(text[i:m.start()])
        i = matching_brace(text, m.end() - 1) + 1


def strip_math(text):
    text = re.sub(r"\\\((.*?)\\\)", " ", text, flags=re.S)
    text = re.sub(r"\\\[(.*?)\\\]", " ", text, flags=re.S)
    text = re.sub(r"(?<!\\)\$[^$]*\$", " ", text)
    return text


def plain(text):
    """Rough visible text: drop commands but keep their braced arguments."""
    text = strip_math(text)
    text = re.sub(r"\\(?:href)\{[^}]*\}", " ", text)
    text = re.sub(r"\\(?:includegraphics|graphic|label|ref|hyperlink|url|input|include)(?:\[[^\]]*\])?\{[^}]*\}(?:\{[^}]*\})?", " ", text)
    text = re.sub(r"\\[A-Za-z@]+\*?(?:<[^>]*>)?(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"\([-\d.,\s]+\)", " ", text)   # tikz coordinates
    text = text.replace("\\_", "_").replace("{", " ").replace("}", " ").replace("~", " ")
    return re.sub(r"\s+", " ", text).strip()


def visible_len(text):
    """CJK characters count 1, other characters 0.5 (about half width)."""
    n = 0.0
    for ch in text:
        if ch.isspace():
            continue
        n += 1 if ord(ch) > 0x2E80 else 0.5
    return n


def collect_source(path, seen=None):
    """Return (combined text, list of included files)."""
    seen = seen if seen is not None else []
    path = Path(path)
    seen.append(path)
    text = path.read_text(encoding="utf-8", errors="replace")

    def repl(m):
        child = (path.parent / m.group(2))
        if child.suffix == "":
            child = child.with_suffix(".tex")
        if child.exists() and child not in seen:
            return collect_source(child, seen)[0]
        return m.group(0)
    text = re.sub(r"\\(input|include)\{([^}]+)\}", repl, text)
    return text, seen


def parse_frames(text):
    frames = []
    appendix_pos = text.find("\\appendix")
    for k, m in enumerate(re.finditer(r"\\begin\{frame\}(?:<[^>]*>)?(\[[^\]]*\])?", text)):
        end = text.find("\\end{frame}", m.end())
        end = len(text) if end < 0 else end
        rest = text[m.end():end]
        title = ""
        t = re.match(r"\s*\{", rest)
        if t:
            j = matching_brace(rest, t.end() - 1)
            title = rest[t.end():j]
            rest = rest[j + 1:]
        else:
            ft = re.search(r"\\frametitle\{", rest)
            if ft:
                j = matching_brace(rest, ft.end() - 1)
                title = rest[ft.end():j]
        opts = m.group(1) or ""
        if "plain" in opts and not title:
            title = "(plain frame)"
        body = remove_macro_calls(strip_comments(rest), "note")
        frames.append(Frame(k + 1, plain(title) or "", body, text.count("\n", 0, m.start()) + 1,
                            text.count("\n", 0, end) + 1, appendix_pos >= 0 and m.start() > appendix_pos))
    return frames


def frame_for_line(frames, line):
    for f in frames:
        if f.start_line <= line <= f.end_line:
            return f.title or f"frame {f.index}"
    return f"line {line}"


# ---------------------------------------------------------------- checks
def check_wording(frames, cfg):
    out = []
    plus = re.compile(r"[\u4e00-\u9fffA-Za-z\)）]\s+\+\s+[\u4e00-\u9fffA-Za-z\(（]")
    label = re.compile(r"(?:^|[·:：\s])([A-Z])\s*[：:·]")
    house = re.compile(r"SHA-?\d{3}|哈希|checksum|\bhash(es)?\b|\b[0-9a-f]{12,}\b|\brun[_ ]?id\b", re.I)
    files = re.compile(r"\b[\w\-]+\.(?:json|csv|py|log|yaml|yml|ipynb)\b")
    for f in frames:
        src = strip_math(f.body)
        text = plain(f.body)
        for m in plus.finditer(src):
            if "\\(" in src[max(0, m.start() - 3):m.end() + 3]:
                continue
            out.append(Finding("G1-plus-connector", "warn", f.title, "“+” used to join words; write the relation in words.", src[max(0, m.start() - 15):m.end() + 15].strip()))
        for m in label.finditer(f.title):
            out.append(Finding("G2-code-label", "warn", f.title, f"Single-letter label “{m.group(1)}” in a title; use a word.", f.title))
        for term in cfg["code_labels"]:
            if re.search(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])", text):
                out.append(Finding("G2-code-label", "warn", f.title, f"Shorthand/placeholder “{term}” on a slide; use the plain name.", term))
        if not f.appendix:
            for m in house.finditer(text):
                out.append(Finding("G3-housekeeping", "warn", f.title, "Implementation housekeeping (hash/checksum/run id) in the argument; move to notes or the reproduction appendix.", m.group(0)))
            for m in files.finditer(text):
                out.append(Finding("G3-housekeeping", "info", f.title, "File name on a main slide; keep only if the audience needs it.", m.group(0)))
        low = text.lower()
        for ph in cfg["filler_phrases"]:
            if ph.lower() in low:
                out.append(Finding("G4-filler", "warn", f.title, f"Filler/commentary phrase “{ph}”; state the content or delete.", ph))
        hedges = sum(low.count(h.lower()) for h in cfg["hedge_words"])
        is_conclusion = any(c.lower() in f.title.lower() for c in cfg["conclusion_markers"])
        if (is_conclusion and hedges >= 2) or hedges >= 4:
            out.append(Finding("G5-hedging", "warn", f.title, f"{hedges} hedge expressions; commit to the conclusion and keep limitations in one place.", ""))
    return out


def check_acronyms(frames, cfg):
    out, first = [], {}
    allow = set(cfg["acronym_allow"]) | set(cfg["code_labels"])
    for f in frames:
        text = plain(remove_macro_calls(remove_macro_calls(f.body, "texttt"), "href")) + " " + f.title
        for m in re.finditer(r"(?<![A-Za-z0-9_\-./])([A-Z][A-Z0-9]{1,6})(?![A-Za-z0-9_\-.])", text):
            a = m.group(1)
            if a in allow or a.isdigit():
                continue
            ctx = text[max(0, m.start() - 12):m.end() + 14]
            defined = bool(re.search(re.escape(a) + r"\s*[（(]|[（(]\s*" + re.escape(a) + r"|" + re.escape(a) + r"\s*(?:，|,)?\s*(?:即|指|is|means|stands for)", ctx))
            first.setdefault(a, [f.title, defined])
            if defined:
                first[a][1] = True
    for a, (title, defined) in first.items():
        if not defined:
            out.append(Finding("D1-define-terms", "info", title, f"“{a}” first appears here without a visible definition; define it on or before this slide.", a))
    return out


def check_structure(frames, cfg):
    out = []
    main = [f for f in frames if not f.appendix]
    app = [f for f in frames if f.appendix]
    leads = "|".join(re.escape(m) for m in cfg["lead_macros"])
    for f in frames:
        for m in re.finditer(r"\\(?:" + leads + r")\{", f.body):
            j = matching_brace(f.body, m.end() - 1)
            lead = plain(f.body[m.end():j])
            n = visible_len(lead)
            if n > cfg["max_lead_chars"]:
                out.append(Finding("N1-lead-length", "warn", f.title, f"Lead is about {n:.0f} characters (limit {cfg['max_lead_chars']}); one line states the point.", lead[:60]))
        if not f.title:
            out.append(Finding("N3-missing-title", "warn", f"frame {f.index}", "Frame has no title.", ""))
        pct = len(re.findall(r"\\%|%", f.body))
        has_unit = any(u.strip() and u.strip() != "%" and u in plain(f.body) for u in cfg["units"])
        if pct >= 3 and not has_unit:
            out.append(Finding("N5-derived-only", "info", f.title, "Several percentages but no physical units; show the underlying values as well.", ""))
    titles = {}
    for f in frames:
        if f.title and f.title != "(plain frame)":
            titles.setdefault(f.title, []).append(f.index)
    for t, idx in titles.items():
        if len(idx) > 1:
            out.append(Finding("N2-duplicate-title", "warn", t, f"Title used on frames {idx}; merge or distinguish them.", t))
    allowance = max(cfg["min_appendix_allowance"], int(cfg["max_appendix_ratio"] * len(main)))
    if len(app) > allowance:
        out.append(Finding("N4-appendix-size", "warn", "(appendix)", f"{len(app)} appendix frames (allowance {allowance}); keep only slides that back a claim or answer a likely question.", ""))
    return out


def check_source(text, files, cfg):
    out = []
    if cfg["single_file"] and len(files) > 1:
        out.append(Finding("M1-split-source", "warn", "(source)", f"Source spread over {len(files)} files; keep one editable file when the author wants it.", ", ".join(p.name for p in files[1:4])))
    for m in re.finditer(r"\\newcommand\{\\([A-Za-z@]+)\}", text):
        j = text.find("{", m.end())
        if j < 0:
            continue
        body = text[j:matching_brace(text, j) + 1]
        if "\\begin{frame}" in body:
            out.append(Finding("M2-frame-macro", "warn", f"\\{m.group(1)}", "Frame defined inside a macro; source order no longer matches page order.", m.group(1)))
    return out


def check_graphics(text, base, frames):
    out = []
    for m in re.finditer(r"\\(?:includegraphics|graphic)(?:\[[^\]]*\])?\{([^}#]+)\}", text):
        name = m.group(1).strip()
        if name.startswith("\\"):   # loop variable or macro, resolved at build time
            continue
        cands = [base / name] + [base / (name + ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".eps")]
        if not any(c.exists() for c in cands):
            line = text.count("\n", 0, m.start()) + 1
            out.append(Finding("V2-missing-figure", "fail", frame_for_line(frames, line), "Referenced figure not found.", name))
    return out


def check_log(log_path, frames, cfg):
    out = []
    log = Path(log_path).read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r"Overfull \\([hv])box \(([\d.]+)pt too (?:wide|high)\)[^\n]*?(?:at lines? (\d+)(?:--\d+)?|detected at line (\d+))", log):
        amount = float(m.group(2))
        if amount <= cfg["overfull_tolerance_pt"]:
            continue
        line = int(m.group(3) or m.group(4) or 0)
        kind = "too wide" if m.group(1) == "h" else "too tall"
        out.append(Finding("V1-overflow", "fail", frame_for_line(frames, line), f"Content {kind} by {amount:.1f} pt; inspect the rendered page and fix the layout.", f"line {line}"))
    for m in re.finditer(r"^! (.+)$", log, re.M):
        out.append(Finding("V0-latex-error", "fail", "(build)", "LaTeX error in the build log.", m.group(1)[:80]))
    return out


PRIVATE_BUILTIN = [
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "e-mail address"),
    (r"[A-Za-z]:\\Users\\[^\\\s]+", "Windows user path"),
    (r"/(?:home|Users)/[^/\s]+", "personal home path"),
    (r"\b(?:ghp|gho|github_pat|sk|xox[bp])[-_][A-Za-z0-9_-]{16,}", "access token"),
]


def privacy_scan(paths, terms):
    out = []
    exts = {".tex", ".md", ".txt", ".py", ".json", ".yaml", ".yml", ".csv", ".bib", ".sty"}
    files = []
    for p in paths:
        p = Path(p)
        files += [q for q in p.rglob("*") if q.is_file() and q.suffix.lower() in exts and ".git" not in q.parts] if p.is_dir() else [p]
    for q in files:
        text = q.read_text(encoding="utf-8", errors="replace")
        for pat, what in PRIVATE_BUILTIN:
            for m in re.finditer(pat, text):
                out.append(Finding("P1-privacy", "fail", str(q), f"Possible {what}; anonymise before publishing.", m.group(0)[:40]))
        for t in terms:
            if t and t in text:
                out.append(Finding("P1-privacy", "fail", str(q), "Private term found; anonymise before publishing.", t))
    return out


# ---------------------------------------------------------------- driver
def run(tex, log=None, cfg=None):
    cfg = {**DEFAULTS, **(cfg or {})}
    text, files = collect_source(tex)
    frames = parse_frames(text)
    findings = []
    findings += check_wording(frames, cfg)
    findings += check_acronyms(frames, cfg)
    findings += check_structure(frames, cfg)
    findings += check_source(text, files, cfg)
    findings += check_graphics(text, Path(tex).parent, frames)
    if log:
        findings += check_log(log, frames, cfg)
    if cfg["private_terms"]:
        findings += privacy_scan(files, cfg["private_terms"])
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.check))
    return frames, findings


def report(frames, findings, tex):
    lines = [f"# Deck harness report: {Path(tex).name}", "",
             f"Frames: {len(frames)} (appendix {sum(f.appendix for f in frames)})", ""]
    counts = {s: sum(1 for f in findings if f.severity == s) for s in SEVERITY_ORDER}
    lines.append(f"Fail {counts['fail']} · Warn {counts['warn']} · Info {counts['info']}")
    lines.append("")
    lines.append("| Severity | Check | Frame | Message | Excerpt |")
    lines.append("|---|---|---|---|---|")
    for f in findings:
        ex = f.excerpt.replace("|", "\\|")
        lines.append(f"| {f.severity} | {f.check} | {f.frame} | {f.message} | {ex} |")
    lines += ["", "Manual checks (not automated): intent behind short instructions, tailoring of each case's structure, "
              "figure-text agreement, pacing of proposals vs edits. See references/deck-harness.md."]
    return "\n".join(lines)


SELFTEST_BAD = r"""
\documentclass{beamer}
\newcommand{\lead}[1]{#1}
\newcommand{\caseFrame}{\begin{frame}{Inside a macro}x\end{frame}}
\begin{document}
\begin{frame}{方法 · P：数据处理}
  \lead{这是一个非常非常长的导语句子，它把很多内容都塞进了一行里面，读起来像是在凑字数而不是说明要点，还继续写下去。}
  方法 + 数据 + 工具 共同完成。Ours 优于 Baseline。值得注意的是，结果见下一页。
  输入校验 SHA-256，记录在 result.json。
\end{frame}
\begin{frame}{结论}
  方案可能可行，原因待查，仍需核实，或许需要更多资料。
\end{frame}
\begin{frame}{结论}
  误差 12\%，改进 30\%，提升 45\%。使用 XYZ 方法。
  \includegraphics{figures/does-not-exist}
\end{frame}
\caseFrame
\end{document}
"""

SELFTEST_GOOD = r"""
\documentclass{beamer}
\newcommand{\lead}[1]{#1}
\begin{document}
\begin{frame}{方法：数据处理}
  \lead{先清洗数据，再按统一流程分析。}
  分类模型（CNN）读取样本；分析脚本汇总结果，并与对照组比较。
\end{frame}
\begin{frame}{结论}
  采用方案一：观测 2.4 s，预测 2.5 s。下一步扩大样本量。
\end{frame}
\end{document}
"""

SELFTEST_LOG = "Overfull \\vbox (12.5pt too high) detected at line 6\n"


def selftest():
    import tempfile
    expected_bad = {"G1-plus-connector", "G2-code-label", "G3-housekeeping", "G4-filler", "G5-hedging",
                    "D1-define-terms", "N1-lead-length", "N2-duplicate-title", "N5-derived-only",
                    "M2-frame-macro", "V2-missing-figure", "V1-overflow", "P1-privacy"}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "bad.tex").write_text(SELFTEST_BAD, encoding="utf-8")
        (d / "good.tex").write_text(SELFTEST_GOOD, encoding="utf-8")
        (d / "bad.log").write_text(SELFTEST_LOG, encoding="utf-8")
        _, bad = run(d / "bad.tex", d / "bad.log", {"private_terms": ["工具"]})
        _, good = run(d / "good.tex")
    got = {f.check for f in bad}
    missing = expected_bad - got
    good_fail = [f for f in good if f.severity in ("fail", "warn")]
    ok = not missing and not good_fail
    print("selftest:", "PASS" if ok else "FAIL")
    if missing:
        print("  checks that did not fire on the bad deck:", sorted(missing))
    for f in good_fail:
        print("  false alarm on the good deck:", f.check, f.message, f.excerpt)
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tex", nargs="?", help="main .tex file")
    ap.add_argument("--log", help="LaTeX .log from the latest build")
    ap.add_argument("--config", help="JSON file overriding defaults (see references/deck-harness.md)")
    ap.add_argument("--json", help="write findings as JSON")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--privacy-scan", nargs="+", metavar="PATH", help="scan files or folders before publishing")
    ap.add_argument("--private-terms", help="text file with one private term per line")
    ap.add_argument("--selftest", action="store_true", help="run built-in fixtures")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    cfg = dict(DEFAULTS)
    if a.config:
        cfg.update(json.loads(Path(a.config).read_text(encoding="utf-8")))
    terms = []
    if a.private_terms:
        terms = [t.strip() for t in Path(a.private_terms).read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    if a.privacy_scan:
        findings = privacy_scan(a.privacy_scan, terms + cfg.get("private_terms", []))
        for f in findings:
            print(f"{f.severity}\t{f.check}\t{f.frame}\t{f.excerpt}")
        print(f"privacy scan: {len(findings)} finding(s)")
        return 1 if findings else 0
    if not a.tex:
        ap.error("give a .tex file, --privacy-scan, or --selftest")
    cfg["private_terms"] = terms + cfg.get("private_terms", [])
    frames, findings = run(a.tex, a.log, cfg)
    print(report(frames, findings, a.tex))
    if a.json:
        Path(a.json).write_text(json.dumps([asdict(f) for f in findings], ensure_ascii=False, indent=2), encoding="utf-8")
    bad = [f for f in findings if f.severity == "fail" or (a.strict and f.severity == "warn")]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
