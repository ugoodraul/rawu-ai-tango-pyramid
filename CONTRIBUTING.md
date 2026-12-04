# Contributing to RaWu Py Pyramid

Thank you for your interest in **RaWu Py Pyramid**!

## Maintenance Policy
This toolkit is shared **As-Is** from real-world AI-assisted production workflows. Bug reports and pull requests are welcome, though immediate responses are not guaranteed.

## Pull Request Checklist
1. Keep runtime dependencies at **zero** (Python 3.10+ standard library only).
2. Ensure all tests pass locally:
   ```bash
   python -m compileall core templates examples tests
   python -m unittest discover -s tests -v
   ```
3. Never commit secrets, personal paths, or generated `verify/ledger.json` files.
