# AV-Depot vs. ETF

Compare Germany’s subsidised Altersvorsorgedepot with a self-managed ETF portfolio, using the same own contribution. The calculator shows how subsidies, reinvested tax refunds, costs, market returns and retirement taxation affect the outcome.

The interface is available in German and English. Adjust income, family, insurance and investment assumptions, then select **Calculate / Berechnen**. Results include portfolio values, after-tax payouts, scenario comparisons and a printable PDF report. Amounts can be shown in nominal euros or today’s purchasing power.

## Run locally

Requires Python 3.12. With [uv](https://docs.astral.sh/uv/):

```bash
uv venv -p 3.12 .venv
uv pip install -p .venv -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

Open <http://localhost:8000>. Run the checks with:

```bash
.venv/bin/python -m pytest -q
```

Node.js enables the additional interface and report checks in the test suite.

## Assumptions and limitations

The comparison uses 10,000 shared market paths. Scenario analyses use deterministic returns to isolate individual assumptions. [RULES.md](RULES.md) explains the legal baseline, tax rules, market model and interpretation of results.

Results are illustrative model calculations, not financial, investment or tax advice. Future law, market outcomes and individual circumstances can differ. The model simplifies taxation and insurance and excludes provider-specific guarantees and survivor benefits.

Calculations send inputs to the Python server. Saved settings use browser local storage. PDF reports are created in the browser and may contain income and family details.

## Code

Calculation logic lives in `app/model.py`, tax rules in `app/tax.py`, and the API in `app/main.py`. The interface and German translations are in `app/static/`. Update translations when changing interface text. Update `CALCULATOR_VERSION` in `app/main.py` when changing calculation rules, defaults or response formats.

## License

[MIT](LICENSE).
