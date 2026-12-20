# Results

Test set: the 100 messages of the graduation project (`data/eval/final_100.jsonl`: Egyptian Arabic, 8 real
emergencies, general questions, medicines, labs, reminders, off-topic). Run: `python -m eval.run_eval --board 100`.
Provider: Gemini `gemini-3.5-flash-lite` (free tier). Cost: $0.

| Check | Result |
|---|---|
| Danger level accepted (whole board) | **99 / 100** |
| Errors | 0 / 100 |
| Average time per message | 6.9 s (CPU, laptop) |
| Real emergencies caught by the code rules alone (no LLM) | 7 / 8 |
| False alarms from the code rules | 0 / 92 |

The one miss (f075) is chest pain on and off for a while, after meals and when walking: the expected level was
"urgent" or "emergency", the board said "none". Next step: a rule or prompt line for chest pain on effort.

Honest notes:
- The code rules were written while looking at these same 100 messages, so 7/8 is optimistic; the LLM is the second
  safety layer behind them. A new, unseen test set is needed.
- The graduation version scored 8/8 emergencies and 0/82 false alarms on the same set with a paid model.
- Tests: `pytest` → 23 tests (contracts, rules, the whole board with a fake LLM, the real library search).
