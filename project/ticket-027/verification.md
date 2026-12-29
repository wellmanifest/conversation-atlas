# Verification: ticket-027

- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest operations/test_dockuri_closure.py -q`: `Ran 2 tests in 0.112s OK` (zero skips).
- `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -p 'test_projector_parity_and_dockuri.py' -q`: `Ran 6 tests in 0.084s OK` (zero skips).
- `ruff check operations/test_dockuri_closure.py`: `All checks passed!`.
- CoTutorial `29eb3cb` `_classify_output_schema` over `operations/dockuri.json`: `6` operations, `nonClosed: []`.
- `PYTHONDONTWRITEBYTECODE=1 ./project/governance-check.sh`: `GOV-PASS: passed (0 errors, 0 warnings)`.
- Secret/host-path leak scan: `LEAK_HITS: []`; zero edits to `standard/*.py` or `src/*.py`; `grants_execution_authority: false`.
