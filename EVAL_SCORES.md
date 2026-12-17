# Infinite Intelligence — Eval Battery Scores

12 fresh checkable questions (code x3 executable, math x3, reasoning x2,
knowledge x2, instruction x2). Do not train on them.
Runner: `python3 eval_battery.py --brain gguf|groq|vision|all`
Raw rows: eval_results.jsonl

| Date | Brain | Score | Notes |
|---|---|---|---|
| 2026-12-16 | His own 7B GGUF (infinite-code-7b.gguf) | **8/12** | Misses: fix-add (no add defined), algebra (8 vs 6), weekday (Friday vs Saturday), gold symbol (AU vs Au case). First 10 items 2.2-13.5s via persistent llama-server; last 2 inflated ~124-130s by OOM reload fallback. |
| 2026-12-16 | Groq teacher openai/gpt-oss-120b (labeled teacher) | **12/12** | 0.6-1.0s/item, paced run. Earlier unpaced run hit 10 req/min cap. |
| 2026-12-16 | Vision engine 0.5B | **4/12** | 1.7-6.6s/item. |
