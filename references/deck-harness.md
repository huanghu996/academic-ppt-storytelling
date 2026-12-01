# Deck Harness

`scripts/check_deck.py` checks a Beamer talk before delivery. It turns recurring review corrections into repeatable checks, so problems are caught by the agent rather than by the user. It complements `quality-checklist.md`; it does not judge scientific content.

## Run it

```bash
python scripts/check_deck.py --selftest                     # verify the harness itself
python scripts/check_deck.py main.tex --log main.log        # after every build
python scripts/check_deck.py main.tex --log main.log --strict --json harness.json   # before delivery
python scripts/check_deck.py --privacy-scan <folder> --private-terms private-terms.txt   # before publishing anything
```

Exit code 1 means at least one `fail` (or any `warn` with `--strict`). Read every finding; `info` items are prompts for review, not errors.

Workflow: build → run the harness with the log → fix `fail`, then `warn` → render and look at the pages → rerun until clean → deliver. A clean report does not replace viewing the rendered pages.

## Checks

| ID | Principle | Detects | Severity |
|---|---|---|---|
| G1-plus-connector | No generated style | `+` joining words outside math | warn |
| G2-code-label | No generated style | single-letter labels in titles (`· V：`), shorthand such as Ours / Baseline / Harness / TODO | warn |
| G3-housekeeping | No generated style | hashes, checksums, run IDs on main slides (warn); file names on main slides (info). The appendix is exempt | warn / info |
| G4-filler | No generated style | commentary phrases ("值得注意的是", "下一页", "it is worth noting", ...) | warn |
| G5-hedging | Commit to conclusions | two or more hedges on a conclusion slide, or four or more on any slide | warn |
| D1-define-terms | Define before use | acronyms whose first appearance has no visible definition | info |
| N1-lead-length | One-line lead | lead longer than `max_lead_chars` (CJK = 1, Latin = 0.5) | warn |
| N2-duplicate-title | No repeated pages | identical frame titles | warn |
| N3-missing-title | Readable structure | frames without a title | warn |
| N4-appendix-size | Lean supplement | appendix larger than `max(5, 30 % of main frames)` | warn |
| N5-derived-only | Underlying values | several percentages and no physical units on a slide | info |
| M1-split-source | Maintainable source | source spread over several files (`\input`, `\include`) | warn |
| M2-frame-macro | Source order = page order | frames defined inside `\newcommand` | warn |
| V0-latex-error | Verify the real output | `!` errors in the build log | fail |
| V1-overflow | Verify the real output | `Overfull \hbox` / `\vbox` above the tolerance, mapped to frame titles | fail |
| V2-missing-figure | Verify the real output | referenced figures that do not exist | fail |
| P1-privacy | Anonymise before publishing | e-mail addresses, personal paths, access tokens, user-listed private terms | fail |

## Configuration

Pass `--config harness.json` to override defaults, for example:

```json
{
  "lead_macros": ["lead", "strLead"],
  "max_lead_chars": 36,
  "code_labels": ["Ours", "Baseline", "Harness"],
  "filler_phrases": ["值得注意的是", "下一页"],
  "acronym_allow": ["PDF", "GPU"],
  "single_file": true,
  "overfull_tolerance_pt": 1.0
}
```

`max_lead_chars` depends on font size and slide width: about 36 CJK characters fit one line at 11 pt on a 16:9 Beamer slide. Keep a `private-terms.txt` (one term per line: project names, sites, people, internal paths) outside the repository and pass it to `--privacy-scan` before pushing, sharing, or uploading.

## What stays manual

The harness cannot decide these; check them yourself before delivery:

- **Intent**: for a short instruction, what does the user want the result to express, not just which words to swap?
- **Domain language**: are checks and methods written in the field's own terms (object, criterion, threshold, consequence)?
- **Figure-text agreement**: does each figure show what the adjacent text claims?
- **Tailored structure**: does each case use a structure that fits its point, rather than a copy of another case?
- **Missing prerequisites**: background, definitions, the conclusion, what each component consumes and produces.
- **Pacing**: when the user asks to see a proposal first, propose without editing.

## Extending

Add a check when the same correction appears twice. Give it an ID, a principle from the table above, a fixture line in `SELFTEST_BAD` that triggers it, and confirm `SELFTEST_GOOD` stays clean with `--selftest`.
