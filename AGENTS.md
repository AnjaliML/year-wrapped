# Year Wrapped

For a film, start with [PROMPT.md](PROMPT.md) and [RECIPE.md](RECIPE.md).
Run from this checkout. Keep the input project and renders in a separate local folder.
The repository contains code and fictional examples only.

- Render offline. No account or service is required.
- Keep photos, footage, audio, location records, real plans and exports out of Git.
- Read only the edition requested. Public is the default.
- Use a new output directory for each attempt. Never replace an approved film.
- A render is a local review copy. Publishing or sending it needs a separate instruction.

For a code change, run the tests and both examples from a fresh directory.

```sh
python -m unittest
python wrap.py demo/2026.csv build/check.mp4
python -m yearfilm init ../example-year
python -m yearfilm check ../example-year --cut both
python -m yearfilm render ../example-year ../example-edits --cut both
```
