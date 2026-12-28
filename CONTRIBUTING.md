# Contributing

1. Keep original audio read-only unless a caller confirms an overwrite.
2. Add tests for new detectors, repair operations, tools, and agent steps.
3. Do not commit `.venv`, `dist`, installers, native build folders, or files over 50 MB.
4. Do not commit API keys or local credential files.
5. Run `python scripts/run_cpp_tests.py` and `python -m pytest -q` before proposing a change.
6. Do not describe unfinished work as done.

The project license is not changed by a contribution unless the owner approves that change.
