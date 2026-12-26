# Rework Task ({{CASE_ID}}) — SuperSwarm Context-Pack Enabled

## Objective
Fix `{{TARGET_FILE}}` so all tests in `test_case.py` pass
(run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `{{DRIFTED_HELPER}}`.

## Injected Deterministic Context-Pack (`CONTEXT_PACK_R1.md`)
```markdown
{{CONTEXT_PACK_MARKDOWN}}
```

## Instructions
Follow the `CONTEXT_PACK` rules: immediately re-read any `[STALE]` files from disk before
editing, avoid every listed dead end, fix the target module cleanly, and verify with
`python3 -m unittest test_case.py -v`.
