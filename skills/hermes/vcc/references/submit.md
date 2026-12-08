# End-to-end: first submission

Exercise the whole pipeline — download → build a prediction → submit → check status. A released
build already points at production; nothing to configure (see auth.md).

## 1. Download the challenge data

```bash
mkdir -p ~/vcc-data && cd ~/vcc-data
vcc datasets list
vcc datasets download controls -o ~/vcc-data/vcc_2026_controls.zip   # ~630 MiB, resumable, checksum-verified
# Final phase: the D/E/F bundle is `controls-final` instead (`vcc whoami` shows the phase).
# It saves as vcc_2026_controls_final.zip, so unzip that file instead of the one below:
#   vcc datasets download controls-final -d ~/vcc-data
#   unzip -o -j ~/vcc-data/vcc_2026_controls_final.zip "*gene_names.csv" "*pert_counts.csv" "*manifest.json" -d ~/vcc-data
unzip -o -j ~/vcc-data/vcc_2026_controls.zip \
  "*gene_names.csv" "*pert_counts.csv" "*manifest.json" -d ~/vcc-data
```

## 2. Get a prediction `.vcc`

- **Real prediction:** `vcc prep your_pred.h5ad -g ~/vcc-data/gene_names.csv --perts ~/vcc-data/pert_counts.csv -o ~/vcc-data/pred.vcc`
  (validates the phase's contexts, targets, and per-perturbation cell counts against the official list)
- **Throwaway test file** (random noise, for exercising the pipeline — it doesn't predict well; see Expectations).
  **Validation phase only:** in the final phase (`vcc whoami` shows `phase: final`), don't submit
  it. It becomes the team's latest final entry and replaces their real one.

```bash
vcc sample \
  -g ~/vcc-data/gene_names.csv \
  -p ~/vcc-data/pert_counts.csv \
  -o ~/vcc-data/sample.vcc -f      # -f overwrites an existing file. Full size is the DEFAULT:
                                    # 3 contexts x 300 perturbations x 400 cells = 360,000, which
                                    # is what the scorer's cell-count check requires. (--no-full
                                    # makes a small file for upload testing; the scorer rejects it.)
```

## 3. Submit

```bash
vcc submit ~/vcc-data/sample.vcc -m "first submission"
```

Validates, uploads (resumable — `vcc submit <file> --resume` continues an interrupted upload),
and starts scoring.

## 4. Check status

```bash
vcc status <entry-id> --wait      # streams until published (scored) or failed; exits non-zero on failure
```

## Expectations
- A `sample` file is random noise, so it does **not** predict well. Reaching `published` tells you
  the submit path works; it says nothing about model quality. Do not interpret a sample's scores
  for the user, in either direction — report the numbers the CLI printed and leave it there.
- **A submission must be full-size** — the `sample` default, or a real prediction with the right
  per-perturbation cell counts. The scorer verifies each perturbation has exactly its official cell
  count and that no control cells are submitted; anything off is rejected server-side before it
  reaches `published`.
- **One submission per team at a time** (HTTP 409 otherwise) — wait for the current one to finish.
- **The final phase is blind.** When `vcc whoami` shows `phase: final`, a final submission reaches
  `published` with `Partition: test` and **no scores** (every score field is null in `--json`).
  That is the correct, expected outcome: don't report missing scores as a failure, and don't
  suggest resubmitting to see one. Scores appear only after the winners are announced.
- **In the final phase, use the final controls.** Download `controls-final` (D/E/F), not
  `controls` (A/B/C). A file prepped with 0.3.0 or newer from the validation bundle is refused by
  `vcc submit` before upload, and that refusal doesn't use a submission. A `.vcc` made with an
  older `vcc` doesn't record its contexts, so it uploads and fails only at scoring: re-prep it with
  0.3.0 first. The final phase needs `vcc` 0.3.0 or newer;
  an older one is refused with an upgrade message (`uv tool upgrade vcc-cli`).
- **Two final submissions per team per UTC day.** Only the last final entry your team makes will be
  considered for prizes. When a newer final submission is scored, the older one is removed, so `vcc status <older-id>` then
  reports it as not found. A submission that finishes scoring after a newer one shows
  `superseded`. Both are expected, not failures.
