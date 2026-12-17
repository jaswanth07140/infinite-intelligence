# Luna teacher retrain

Owner order 2026-12-17: Luna teaches Infinite Intelligence everything.

- Luna's 7B GGUF is absent locally (checked: genesis/models/ holds only
  his own infinite-code-7b.gguf) and gone from Kaggle outputs.
- `luna_teacher_retrain.ipynb` is self-contained: 380-row dataset
  embedded, proven QLoRA recipe (Qwen2.5-Coder-7B, r16/alpha32,
  cutoff 1024, lr 1e-4, 3 epochs, warmup_steps), held-out 12 scoring,
  GGUF Q4_K_M converted in /tmp (working-dir fill lesson), split parts
  + SHA256 for download. All cells compile-checked.
- Launch: upload to Kaggle (Owner0714), GPU T4 x2, Internet on,
  run cells individually. Parent/browser launches; not launched here.
- Name rule: file becomes Luna only if held-out >= 9/12 (her original).
  Then place at `genesis/models/teachers/luna-7b.gguf`.
- Router: his own GGUF first (engine), then Luna teacher labeled
  (genesis/luna_teacher.py, port 8092, sequential RAM), then
  Antigravity, Nova teacher, Groq, Vision, Pollinations.
  Teacher, never engine. Until the file lands her slot raises
  honestly; no stock model wears her name.
- Teaching now: luna_teacher.py teach imports her 380 lessons into
  his memory labeled Luna teacher (dataset path, no GGUF needed).
