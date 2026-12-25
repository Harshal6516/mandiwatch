# MandiWatch

Collects Indian mandi, wholesale and retail food prices into a tested DuckDB database.

## Rules

- Work on one task at a time. Write tests before code.
- Tests never use the network.
- Never commit secrets, raw data or the database.
- Ask before adding a new dependency.
- Prices are stored in rupees per kg. Missing days stay missing, never 0.
- Bad rows go to `rejected_rows` with a reason. Never delete silently.
- Record every measured number in RESULTS.md with the command that produced it.

## Commands

- Tests: `uv run pytest`
- Lint: `uv run ruff check` and `uv run ruff format`
