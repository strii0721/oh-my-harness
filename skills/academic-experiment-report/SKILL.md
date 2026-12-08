---
name: academic-experiment-report
description: >-
  Generate publication-grade academic experiment reports in LaTeX/PDF with
  Nature-style vector figures, complete metric tables, rigorous equations with
  symbol-by-symbol explanations, and strict Chinese/English typography (Bold
  SimHei for Chinese headings, Regular FangSong for Chinese body, Bold Times
  New Roman for English headings, Regular Times New Roman for English body).
  Use this skill whenever the user asks to write, format, render, or compile
  an academic experiment report, benchmark analysis, or technical PDF report.
---

# Academic Experiment Report (LaTeX / PDF)

Use this workflow to produce clean, publication-grade academic experiment reports in LaTeX/PDF from experimental logs, metric summaries, and benchmark outputs.

## 1. Typography & Font Specification (Mandatory)

Configure `fontspec` + `xeCJK` (compiled via `tectonic` or `xelatex`) with the following exact font mapping:

- **Chinese Headings** (`\sffamily\bfseries` in titles, sections, table headers, caption labels): **Bold SimHei（加粗黑体）**
- **Chinese Body Text** (`\rmfamily` in abstract, paragraphs, lists, caption body): **Regular FangSong（正常粗细仿宋）**
- **English Headings** (`\sffamily\bfseries`): **Bold Times New Roman**
- **English Body Text** (`\rmfamily`): **Regular Times New Roman**
- **Text Color**: **All document text must be pure black (`#000000`)** — including title, subtitle, metadata line, section headings, running headers/footers, captions, tables, and hyperlinks (`linkcolor=black, citecolor=black, urlcolor=black`). Color is reserved strictly for figures and subtle table header shading/rules.

On Linux/WSL2 with Windows fonts mounted at `/mnt/c/Windows/Fonts/`:

```latex
\usepackage{fontspec}
\usepackage{xeCJK}
\setmainfont{times.ttf}[
  Path=/mnt/c/Windows/Fonts/,
  BoldFont=timesbd.ttf,
  ItalicFont=timesi.ttf,
  BoldItalicFont=timesbi.ttf
]
\setsansfont{times.ttf}[
  Path=/mnt/c/Windows/Fonts/,
  BoldFont=timesbd.ttf,
  ItalicFont=timesi.ttf,
  BoldItalicFont=timesbi.ttf
]
\setmonofont{DejaVu Sans Mono}
\setCJKmainfont{simfang.ttf}[
  Path=/mnt/c/Windows/Fonts/,
  AutoFakeBold=1.8
]
\setCJKsansfont{simhei.ttf}[
  Path=/mnt/c/Windows/Fonts/,
  AutoFakeBold=2.2
]
\setCJKmonofont{Noto Sans Mono CJK SC}
```

If `/mnt/c/Windows/Fonts/` is unavailable on a given machine, check `fc-list` for installed `Times New Roman`, `SimHei`/`STHeiti`, and `FangSong`/`STFangsong` fonts and map them equivalently. Set Chinese caption/abstract labels cleanly:

```latex
\captionsetup{font={small,rm}, labelfont={sf,bf,color=black}, labelsep=period}
\renewcommand{\abstractname}{\sffamily\bfseries 摘\quad 要}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}
```

## 2. Academic Writing & Structure Standards

1. **Scientific Prose Only**: Write in formal academic Chinese suitable for scientific communication. Strictly prohibit engineering slang, colloquialisms, or implementation jargon (e.g., avoid terms like "smoke", "跑通", "打满", "裸跑", "刷分", "拉回", "坑", or raw file/process names like `jsonl`, `nohup`, `rsync` in prose).
2. **Coherent, Non-Redundant Narrative**: Organize sections logically (Abstract → Background, Formalization & Evaluation Design → Core Experiments → External/Cross-Domain Validation → Comparative Benchmarks → Discussion & Conclusions → Appendices). Whenever multiple sentences repeatedly explain the same already-clear concept, delete the redundant restatements.
3. **No Defensive Writing**: State experimental designs, numerical outcomes, and analytical conclusions directly and objectively. Do not scatter defensive disclaimers, apologetic caveats, or repetitive limitation remarks throughout the main body.
4. **Centralized Limitations Appendix**: Consolidate all methodological and empirical limitations into a single dedicated appendix section at the very end of the document (e.g., **Appendix B: 实验与方法学局限性汇总**).

## 3. Mathematical Formulas & Symbol Explanations

- Render all key preprocessing, model, loss, and evaluation metric equations using numbered `equation` environments (`amsmath`, `amssymb`, `bm`).
- **Every displayed equation must be immediately followed by an explicit, item-by-item explanation of every symbol** appearing in that equation (including dimensions, domains, units, or boundary values).

## 4. Nature-Style Vector Figures

Generate figures programmatically from actual experimental output files using `matplotlib` and save every figure as a **vector PDF** (`fig*.pdf`):

- Embed TrueType fonts cleanly (`pdf.fonttype = 42`, `ps.fonttype = 42`).
- Use a restrained, high-contrast scientific palette (e.g., NPG palette: `#E64B35`, `#4DBBD5`, `#00A087`, `#3C5488`, `#F39B7F`, `#8491B4`).
- Hide top and right spines (`axes.spines.top = False`, `axes.spines.right = False`), use bold lowercase panel labels (`a`, `b`, `c`), include error bars (`SEM`/`SD`) where applicable, and write self-contained, informative captions.
- **Zero Text/Legend Overlap**: Place legends outside the plot area (above or below the axes via `bbox_to_anchor`) whenever bars, data labels, or reference lines could collide with the legend, and verify every standalone figure at high DPI (`200 DPI`) before embedding.

## 5. Programmatic Tables & Wide Metric Layouts

- Populate all LaTeX tables programmatically from source JSON/CSV/Markdown data via Python so zero transcription errors occur.
- Use `booktabs` (`\toprule`, `\midrule`, `\bottomrule`) with subtle header shading (`\rowcolor{tblhead}`) and no vertical rules; bold the leading model/baseline per metric.
- For wide multi-metric tables (e.g., 15+ metrics), use `pdflscape` + `\resizebox{\linewidth}{!}{...}` in an Appendix section so all columns remain crisp and readable without clipping.

## 6. Compilation & Mandatory Visual Verification

1. Compile with `tectonic <report>.tex` (or `xelatex`), inspecting warnings for any `Overfull \hbox` or missing glyphs; resolve any layout overflow before finishing.
2. Render pages to PNG (`pdftoppm -png -r 130 <report>.pdf /tmp/preview/page`) and visually inspect representative pages (title/abstract, formula pages, all figure pages, and landscape appendix tables) to confirm:
   - Headings and body fonts match Section 1;
   - No figure label overlaps, no text clipping, and no table overflow;
   - Equations and symbols render cleanly.
3. Deliver the final PDF to the requested output directories (and sync any external copy location requested by the user, verifying identical file hashes).
