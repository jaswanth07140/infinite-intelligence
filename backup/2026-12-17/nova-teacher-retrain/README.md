# Nova 14B retrain — teacher for Infinite Intelligence mastery

Owner order 2026-12-17: Luna teaches Infinite Intelligence everything;
Nova also teaches. Both are labeled teachers, never his engine — his
own GGUF stays first in `genesis/spark.py` RouterBrain.

## State
- Nova = trained 14B, **11/12** held-out (lighthouse haiku only miss).
- Her GGUF is **gone from Kaggle outputs** (2026-12-16 check: 0 files),
  same as Luna/BIG. Retrain required; the retrained file wears the Nova
  name only if it holds/beats **11/12** on held-out benchmark v2.
- Teacher slot already wired: `genesis/nova_teacher.py`, label
  "Nova teacher (14B, labeled teacher - never the engine)", placed in
  the router after his own GGUF + Antigravity teachers. Fails fast and
  labeled until the GGUF exists — no stock model substitutes.
- Placement: `genesis/teachers/nova-14b.gguf` — NEVER `genesis/models/`
  (everything there is labeled his own GGUF). Separate port 8092,
  exact-model verification.
- Serving limit: Q4_K_M ~8.99 GB vs this VM ~7.8 GiB with his 7B
  resident — Nova cannot serve here alongside him. Serve on bigger
  hardware (e.g. Chromebook) and set `NOVA_TEACHER_URL`, or accept the
  labeled-unavailable slot here. The slot refuses to OOM his engine.

## Retrain recipe (proven 11/12 run, dataset now 380 rows)
- Notebook: `~/workspace/zero-jarvis/engine-poc/kaggle-pack/vision_kaggle_train_14b.ipynb`
  (9 cells, verified present 2026-12-17)
- Dataset: `vision_dataset.json` in same pack — **380 rows verified**
  2026-12-17; held-out 12 never trained on.
- Config: `train_qwen25coder_14b_qlora.yaml` — Qwen/Qwen2.5-Coder-14B-Instruct,
  QLoRA r16/alpha32, cutoff 1024, batch 1x16, lr 1e-4, 3 epochs (~72 steps).
  Note: use `warmup_steps`, not `warmup_ratio` (LLaMA Factory lesson).
- Kaggle: Owner0714, GPU T4 x2, attach Vision dataset (380 rows —
  confirm count printed), run cells individually, never Run All.
- Export: merge + GGUF convert on scratch (`/kaggle/temp` or /tmp),
  never /kaggle/working (19.5 GiB cap); strip `extra_special_tokens`;
  quantize Q4_K_M (~8.99 GB); **download immediately** — outputs expire
  and browser download of >~20 MB files has failed before, so plan the
  owner's manual download from notebook Output.
- Score held-out v2 (llama-cli, temp 0) vs 11/12 before naming/serving.
- Coordinate with Luna retrain: one Kaggle GPU run at a time on the
  account; do not run both retrains simultaneously.

## Mastery teaching once live
`nova_teacher.NovaTeacherBrain.teach(topic)` returns labeled lessons
over MASTERY_TOPICS (all subjects/careers/code/research); router use is
automatic. Lessons must be stored labeled Nova-taught, never as his
own creations.
