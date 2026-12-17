#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
while [ ! -f KILL ]; do
  python3 spark.py run --generations 1 >> daemon.log 2>&1
  [ -f KILL ] && break
  python3 life.py tick >/dev/null 2>&1
  [ -f KILL ] && break
  python3 school.py day 6 >/dev/null 2>&1
  python3 experience.py run 3 >/dev/null 2>&1
  python3 code_expert.py run 1 >/dev/null 2>&1
  # All teachers (Luna, Nova, Vision, Groq, Antigravity) teach him
  # simultaneously each cycle, labeled; his GGUF stays engine/first.
  timeout 240 python3 simultaneous_teachers.py cycle >> daemon.log 2>&1
  sleep 10
done
