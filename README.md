# System Design for Agentic AI: companion code

Companion repository for *System Design for Agentic AI: The Book and Interview Guide for Distributed Foundations, Models as Components, Knowledge and Memory, Harnesses and Loops, Control Planes and Twelve Worked Architectures* by Rajesh Ranjan Mahapatra (AI at Work series).

- `designlab/` – the system built across the book, chapter by chapter, against the synthetic Lakeshore Travel Group corpus.
- [`designlab/designlab_definitive/`](designlab/designlab_definitive/) – supplementary labs for the Definitive Mastery edition (Chapter 5 foundations, Chapter 11 planning, Chapter 24 verification, Chapter 26 deploy). [How to run the tests](designlab/designlab_definitive/README.md).
- [`companion/`](companion/) – Visual Edition laboratories (`effect_recovery`, `load_scheduler`, `recovery_races`, `retrieval_lab`, `knowledge_lifecycle`, `planner_comparison`, `trust_deployment`, `supply_chain`, `evaluation_audit`, `evidence_audit`, `companion_guide`). Run the commands from that directory. [Chapter map, commands, and figures that differ from the book](companion/README.md).
- `figures/src/` – source for every figure (Graphviz, PlantUML, matplotlib), rendered by `build/render_figures.py`.
- `build/` – the Kindle EPUB build pipeline.

Work in progress; updated as chapters are written.
