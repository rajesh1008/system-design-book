# designlab code

The labs for *System Design for Agentic AI* live in [`designlab/`](designlab/).
They need Python 3.11 or later and nothing else.

The Definitive Mastery edition laboratories are the sibling package
[`designlab_definitive/`](designlab_definitive/). Chapter map, test commands,
and the labelled skips for TLC, kubeconform, and Terraform are in
[`designlab_definitive/README.md`](designlab_definitive/README.md).
`./run_all.sh` covers [`designlab/`](designlab/) only.

    cd designlab
    ./run_all.sh              # tests: offline, then live if a key is set
    python3 -m corpus.demo    # any lab: common, corpus, bank, chain

See [`designlab/README.md`](designlab/README.md) for the module list,
install steps, every lab command, the pinned model IDs and how live calls
are kept safe and cheap.
