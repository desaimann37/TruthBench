# Synthetic run records

Use this folder for shareable examples of the pilot record format. Start with a completed Standard benchmark run and an agent timeout. When adding examples, use the same batch and run-folder layout as the app. Use fabricated data so teammates can load the examples offline. [Pilot record contract](../TruthBench_Responsibilities.md#interface-decisions-for-the-pilot)

## First handoff example

[synthetic/](synthetic/) is a sample data directory with one batch and two run records. One run is a completed Standard benchmark submission with a fabricated held-out pass. The other is an agent timeout with no scorable submission. Both are synthetic and contain no real benchmark cases or model output. Copy the directory to a separate development data location before adding notes or testing exports.
