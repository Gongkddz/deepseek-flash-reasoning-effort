# Third-party notices

This repository redistributes files from third-party projects. Their licenses
and copyright notices are reproduced or referenced below. The MIT license in
[LICENSE](LICENSE) applies to the original code and data of this project only.

## Elsevier CAS LaTeX class

Files: `paper/cas-sc.cls`, `paper/cas-common.sty`, `paper/cas-model2-names.bst`

Copyright 2019–2024 Elsevier Ltd. Distributed under the LaTeX Project Public
License (LPPL), version 1.3c or later. The original copyright headers are kept
in each file. The class is used here as a typesetting template; publisher
branding has been removed in `paper/main.tex` and no Elsevier journal name,
logo or imprint appears in the rendered manuscript.

- LPPL 1.3c: https://www.latex-project.org/lppl.txt

## STIX Two Math

Used as the mathematics font through `unicode-math` in `paper/main.tex`.
STIX Two Math is distributed with TeX distributions under the SIL Open Font
License 1.1. No font file is included in this repository; the build uses the
copy installed with MiKTeX/TeX Live.

- SIL OFL 1.1: https://scripts.sil.org/OFL

## Times New Roman

Referenced by name in `paper/main.tex` and resolved from the operating system
at build time. The font file is not redistributed here.

## `stix.sty` and `charis.sty`

The two files of that name in `paper/` are empty local stubs, written for this
project. They intercept the CAS class's unconditional loading of the Type 1
STIX and Charis packages, which do not render mathematical symbols correctly
under XeLaTeX. They contain no third-party code.

## Model, endpoint and documentation

The benchmark calls a commercial model endpoint. Model weights, service and
pricing belong to their providers. Two vendor documentation pages are cited in
the manuscript and are not redistributed:

- DeepSeek API documentation, "Thinking mode"
- OpenRouter model and reasoning-token documentation

## Cited research

The manuscript cites published research (chain-of-thought prompting, test-time
compute scaling, DeepSeek-R1, process supervision, ReAct, sparse mixture of
experts, agent surveys, SWE-bench, code evaluation). Those works remain the
property of their authors; only bibliographic references are included.
