# Contributing to EnergyCost

- Document version: 1
- Last modified: 2026-12-29

Contributions in English or Greek are welcome. Οι αναφορές και οι προτάσεις στα ελληνικά είναι ευπρόσδεκτες.

## Report a problem

Use the bug, billing discrepancy or feature form. Give the Home Assistant and integration versions. Use fictional sensor names and synthetic readings. For a billing discrepancy, isolate one charge, show its formula and describe the rounding method. Include a public tariff reference if available. Do not upload a bill, a real CSV, raw logs or a full configuration.

For vulnerabilities follow [SECURITY.md](SECURITY.md).

## Prepare a change

1. Start a branch from `develop` in your fork. Keep the change focused and preserve existing entity IDs.
2. Keep user-specific files under the ignored `local/` directory. Configure GitHub noreply if you want to keep your address private.
3. Add a synthetic regression test. Keep `strings.json` and both translation files in sync. Update the [English](docs/guide.md) and [Greek](docs/guide.el.md) guides when changing the flow.
4. Run the tests from the project root.

```sh
PYTHONPATH=custom_components/energycost python3 -m unittest discover -s tests
```

PowerShell

```powershell
$env:PYTHONPATH = 'custom_components/energycost'
python -m unittest discover -s tests
```

Use a disposable Home Assistant instance for setup, upgrade and UI changes. Confirm that existing supplies still load and compare the example in the README. Check the staged diff for identifiers and private files before committing.

Open a pull request against `develop`. Describe the behavior, include your test results and note any compatibility impact. Avoid changes to unrelated tariffs or automatic data retrieval.
