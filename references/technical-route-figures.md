# Technical-Route Figures and Plain Scientific Wording

Use this reference when a slide explains a method, a pipeline, a division of work between people, models or tools, or a staged acceptance process. It records a restrained, journal-figure style (in the spirit of Nature method schematics) and wording rules that keep slides from reading as machine-generated.

The two halves belong together: a clean diagram with vague, hedged, or jargon-heavy text still looks generated.

## 1. What a route figure must show

A route figure answers one question: **what goes in, what is done, what comes out, and who does it.** Before drawing, fill in for every stage:

| Field | Placeholder |
|---|---|
| Stage name | short verb + object, e.g. `<collect data>`, `<process>`, `<analyse>`, `<validate>` |
| Actor | who or what performs it: `<person / model / script / instrument>` |
| Input | `<sources the stage receives>` |
| Operation | one or two concrete steps, each a verb phrase |
| Output handed on | `<artifact the next stage receives>` |
| Acceptance check | `<criterion> + <threshold>` that must hold before hand-off |

If a field cannot be filled from the real implementation, do not invent it. Read the code, configuration, protocol, or logs first and describe what actually happens, including which steps are automated and which are manual.

## 2. Layout patterns

Pick the pattern that matches the argument, not the one that looks busiest.

**a. Panel route (input → process → output).** Three or four panels left to right. Each panel: a thin colored top rule, a small colored tag naming the actor, a bold short title, one thumbnail of a real intermediate result, two numbered steps, and one colored output tag. Thin arrows between panels. One muted line at the bottom for a principle that spans all stages.

**b. Swimlane (who does what, in which order).** Rows are actors, columns are numbered stages. Boxes appear only where an actor works; elbow arrows show hand-offs; a bottom row names the acceptance check of each stage. Use it when the division of labor is the point.

**c. Level matrix (same process, different levels of information or detail).** Rows are cases or levels (e.g. coarse / intermediate / detailed), columns are the same numbered stages, each cell states what that level does at that stage, and a colored bar on the cell marks the actor. Write "—" where a stage is not needed; that honesty is part of the message. Prefer this to repeating a swimlane for a second case.

**d. Gate list (staged acceptance).** Numbered boxes, each with actor tag, check name, and the criterion with its threshold, written in the field's own terms. One bar at the bottom states the stop rule (e.g. "no stage starts until the previous check passes").

Number stages consistently. Once stages are numbered, slide titles inside a case can follow them ("Case A: 3 <stage name>"). When a later case is organised by level instead, title by level ("Case B · <level>: <topic>").

## 3. Visual rules

- **Palette**: one color per actor or object, fixed for the whole deck. A workable set: blue `#244C91`, teal `#176D68`, ochre `#B6552B`, wine `#8D2739` for failures or assumptions, ink `#202A35` for text, muted `#4D5D6D` for secondary text. Light fills use the same hue at 7–10 % tint.
- **Lines**: thin (0.45–0.8 pt) rules and borders, small rounded corners (about 1.6 pt), `Stealth` arrowheads; arrows stay muted unless the arrow itself is the message.
- **Numbers**: small filled circles with white digits for steps; no decorative icons.
- **Thumbnails**: real intermediate results, not stock illustrations or generated images.
- **Type**: tag 8–9 pt bold colored; title 12–15 pt bold; body 7.5–8.5 pt; nothing below about 7 pt. CJK text needs boxes at least about 2 cm wide or it is stretched and looks broken.
- **White space**: generous gaps between panels; no shadows, gradients, glow, 3D, or emoji.
- **Data figures**: draw from the actual data file with a script kept beside the slides; use log axes when values span orders of magnitude; add a reference line (e.g. "prediction = observation") when comparing two quantities that should agree.

TikZ starting styles for this look:

```latex
\tikzset{
  rhead/.style={anchor=south west,inner sep=0pt,font=\bfseries\fontsize{9}{11}\selectfont},
  rsub/.style={anchor=north west,inner sep=0pt,font=\fontsize{7.6}{9.6}\selectfont,text=muted,align=left},
  rtxt/.style={anchor=west,inner sep=0pt,font=\fontsize{8.3}{10.4}\selectfont,text=ink,align=left},
  rdot/.style={circle,fill=#1,text=white,font=\bfseries\fontsize{6.8}{7}\selectfont,inner sep=0pt,minimum size=3.5mm},
  rarr/.style={-{Stealth[length=2.6mm,width=2mm]},line width=1.1pt,draw=#1,shorten <=2pt,shorten >=2pt},
  rchipf/.style={fill=#1,text=white,rounded corners=4.5pt,inner xsep=3.5pt,inner ysep=1.6pt,font=\fontsize{7.6}{9}\selectfont,anchor=west},
}
% numbered step: \node[rdot=teal] at (x,y) {1}; \node[rtxt] at (x+.28,y) {<step text>};
```

In Beamer, define macros that take `#1` arguments in the preamble, never inside a frame body.

## 4. Wording rules (avoid the generated tone)

- **One-line lead.** The sentence under the title states the slide's point in one line (about 36 CJK characters, or 70 Latin characters, at 11 pt on 16:9). Two-line leads push content off the slide and read as padding.
- **The field's own terms.** Describe checks and methods the way a practitioner in the field would, not in software or tool vocabulary. Write a check as object + criterion + threshold + consequence: "<object> differs from <reference> by more than <threshold> → <action>".
- **No plus signs as connectors.** Write the relation in words ("X retrieves Y and refers to Z"), not "X + Y + Z". Plus signs are for arithmetic.
- **No code labels.** Do not label stages with single letters or show shorthand such as "Ours", "Baseline", "TODO"; write the full names in the talk's language.
- **No housekeeping on slides.** Hashes, checksums, file names, run IDs, and reproducibility trivia belong in notes or a reproduction appendix, not in the argument.
- **No filler sentences.** Delete lines that only restate, generalise, or comment on the next slide. If a caption does not help read the figure, remove it.
- **Define before comparing.** Every variant, label, metric, or test condition in a comparison is defined on or before that slide; a short definition slide often comes before the comparison. Unexplained letters or codes are removed or explained.
- **Underlying values, not only derived metrics.** Show the compared quantities with units and let the chart show agreement; a percentage or score alone hides what was compared.
- **State the conclusion.** A case ends with a decision and one concrete next step. Keep limitations together on a limitations slide instead of hedging every sentence.
- **Explain metrics plainly.** If a metric name is needed, explain it in one clause, or replace it with the conclusion it supports.
- **No unsupported verbs.** Use "learns", "collaborates", "discovers" only when the implementation really does that; otherwise "refers to", "retrieves", "calls".

## 5. Before delivery

- Compile and render every page. Fix every overflow warning, then look at the pages for overlaps the log does not report (boxes on boxes, text running into bars, labels on legends).
- Check that each actor or object keeps its color on every slide.
- Check that numbers on route and summary slides match the data files.
- Keep the appendix to slides that back a claim in the main talk or answer a likely question.
- Run `scripts/check_deck.py` (see `deck-harness.md`).
