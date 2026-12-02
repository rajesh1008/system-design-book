# System Design for Agentic AI: companion code

Companion repository for *System Design for Agentic AI: The Book and Interview Guide for Distributed Foundations, Models as Components, Knowledge and Memory, Harnesses and Loops, Control Planes and Twelve Worked Architectures* by Rajesh Ranjan Mahapatra (AI at Work series).

- `designlab/` – the system built across the book, chapter by chapter, against the synthetic Lakeshore Travel Group corpus.
- [`designlab/designlab_definitive/`](designlab/designlab_definitive/) – supplementary labs for the Definitive Mastery edition. [How to run the tests](designlab/designlab_definitive/README.md). The folders are [`foundations/`](designlab/designlab_definitive/foundations/) (Ch. 5), [`transactions/`](designlab/designlab_definitive/transactions/) (Ch. 6), [`planning/`](designlab/designlab_definitive/planning/) (Ch. 11), [`learning/`](designlab/designlab_definitive/learning/) (Ch. 13), [`interaction/`](designlab/designlab_definitive/interaction/) and [`realtime/`](designlab/designlab_definitive/realtime/) (Ch. 16), [`multiagent/`](designlab/designlab_definitive/multiagent/) (Ch. 18), [`integration/`](designlab/designlab_definitive/integration/) (Ch. 20), [`assurance/`](designlab/designlab_definitive/assurance/) (Ch. 23), [`verification/`](designlab/designlab_definitive/verification/) (Ch. 24), [`deploy/`](designlab/designlab_definitive/deploy/) (Ch. 26), and [`casestudies/`](designlab/designlab_definitive/casestudies/) (Ch. 29).
- [`companion/`](companion/) – Visual Edition laboratories (`effect_recovery`, `load_scheduler`, `recovery_races`, `retrieval_lab`, `knowledge_lifecycle`, `planner_comparison`, `trust_deployment`, `supply_chain`, `evaluation_audit`, `evidence_audit`, `companion_guide`). Run the commands from that directory. [Chapter map, commands, and figures that differ from the book](companion/README.md).
- `figures/src/` – source for every figure (Graphviz, PlantUML, matplotlib), rendered by `build/render_figures.py`.
- `build/` – the Kindle EPUB build pipeline.

Work in progress; updated as chapters are written.
