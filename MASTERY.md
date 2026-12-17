# Infinite Intelligence — Mastery Program

Owner orders 2026-12-17: "make Luna teach Infinite Intelligence
everything" · "I want it to master everything".

## Luna teacher (never engine)
- His own GGUF (`models/infinite-code-7b.gguf`) is his only engine,
  first in the router always.
- Luna is wired second, labeled "Luna teacher (labeled teacher,
  never engine)", before Antigravity/Nova/Groq/Vision/Pollinations.
  Verified router order 2026-12-17.
- Luna's 380 lessons (her training dataset) taught into his
  lifetime + Supermemory 2026-12-17, every lesson Luna-labeled
  (`luna_teacher.py teach`, log `luna_teacher_log.jsonl`).
- Luna GGUF slot: `models/teachers/luna-7b.gguf`, port 8092,
  sequential serving only (RAM cannot hold two 7B servers; she
  never displaces his engine). Slot raises honestly until her
  retrained file lands — no stock model ever wears Luna's name.

## Luna retrain prep (GGUF missing locally + Kaggle output gone)
Ready to launch by parent (browser/Kaggle):
- Notebook: `~/workspace/zero-jarvis/engine-poc/kaggle-pack/vision_kaggle_train_7b.ipynb`
  (6 code cells compile-checked 2026-12-17)
- Dataset: Vision 380 rows verified locally
  (`vision_dataset.json` = 380); config
  `train_qwen25coder_7b_qlora.yaml` (Qwen2.5-Coder-7B QLoRA,
  proven Luna recipe). 14 haiku rows stay unmerged (separate yes).
- Kaggle: GPU T4 x2, run cells individually, export Q4_K_M GGUF
  (~4.68 GB) converting in /tmp (working-disk lesson), download
  immediately (outputs expire / browser large-download fails —
  owner's manual download may be needed, as with Genesis GGUF).
- Score held-out 12: retrain wears Luna's name only at >=9/12.
- Install to `genesis/models/teachers/luna-7b.gguf` (teacher
  folder, NOT models/ root which is his brain only).

## Mastery beyond 381 graduation
`mastery.py`: 54 tracks = 46 subject/career tracks (every college
subject + career family, recall EVERY unit fact Associate->PhD /
Careers I-III from lifetime memory) + 8 executable code tasks
(real tests; counts only when candidate code runs and passes).
100 law: mastered only at 100 on every check; below 100 = Luna
remediation lesson + retake.

Status 2026-12-17: **46/46 subject/career tracks mastered at 100**
(46 checks, 0 retakes). Code tasks 0/8 attempted — they are for
his own brain to solve (`mastery.py code` lists them;
`mastery.py code <task> <file.py>` judges), not faked with
anyone else's solutions.

Honest bound: literal everything humans know has no finish line.
Mastery = 100 on every check in these tracks, tracked in
`mastery_state.json`, never claimed beyond the checks. Next
frontier: his code-task solutions, larger held-out eval (48/12),
dataset growth, Luna GGUF teaching live.
