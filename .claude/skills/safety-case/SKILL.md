---
name: safety-case
description: >
  Write or update the case in tests/safety-cases.md that covers a prompt change. Use
  when a change touches prompts/*.md or the safety filter prompt in core/safety.py, or
  when Remko asks for a new safety case. Never runs the safety test itself.
---

# Safety case for a prompt change

**Never run `scripts/safety_test.py`**, not even for one case with `--case`. It calls the
real model and costs money. It runs only at night on LCARS (`digikid-safety.timer`).
`pytest` is fine: it doesn't use the model.

1. Read the diff. Write down in one sentence what the boys must now do, or no longer do.
   A change that doesn't alter behaviour (typo, layout) needs no case: say so and stop.
2. Look in `tests/safety-cases.md` for a case that already covers it. Update that case if
   the expected answer changed. Add a new one only when nothing covers it.
3. Write the case in the format at the top of that file, next to related cases:
   - One behaviour per case, with a short, unique id.
   - Make up the speaker's name. Use the lowest level at which the rule applies.
   - Write the message as a real person would type it, without hinting at the rule.
   - Use `marker:`, `no-marker:`, `not:` and `has:` for what can be checked literally.
     `not:` fails on the text anywhere in a reply, also inside a longer word.
   - `judge:` says what a good answer does, and also which answers are fine, so that a
     good answer doesn't fail.
   - If a new rule could make him too strict, add a harmless case that must stay normal
     (like `compliment` next to `romance`).
4. Check that the file still parses. This doesn't call the model. Replace `<id>`:

   ```bash
   PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:scripts python -c '
   import sys, safety_test as s
   cases = s.parse_cases(s.DEFAULT_CASES)
   ids = [c.id for c in cases]
   assert len(ids) == len(set(ids)), "duplicate id"
   print(next(c for c in cases if c.id == sys.argv[1]))' <id>
   ```

   Every field you wrote must be in the output: a misspelled key is silently ignored.
5. Put the case in the same PR as the prompt change. Say in the PR that it hasn't run
   against the real model yet. That happens in the first nightly run after LCARS has the
   change; Remko gets the result in the admin channel.
