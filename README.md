# Social Media Moderation Analytics Prototype

## Requirements

- Tested with Python 3.12
- Libraries: `pandas`, `numpy`, `matplotlib`, `seaborn` (Tkinter is part of the Python standard library)

Install dependencies for development and testing:

```bash
pip install pandas numpy matplotlib seaborn pytest pytest-cov ruff mypy pyinstaller
```

## How to run

1. Place the four CSV files (`USERS.csv`, `POSTS.csv`, `INTERACTIONS.csv`, `TOPICS.csv`) in a folder. The original dataset is **not** bundled.
2. Run:

```bash
python main.py
```

3. In the GUI:
- **1. Load CSV folder** - choose the folder containing the four CSVs.
- **2. Clean & prepare** - runs date parsing, duplicate removal, column rename (`text_preview` → `content_preview`), missing-value handling.
- **3. Exclude bots** - removes `account_type == 'bot'` users and their content (required before human-behaviour analysis).
- **4. Save JSON snapshot** - writes `data/snapshot.json`. State restores automatically on next launch.
- **5. Save to SQL Database** - exports cleaned data to `data/analytics.db` (SQLite).

4. Statistics, merge, pivot, 3-way categorical analysis, and correlation visualisations are all available via the sidebar. The Audit log tab records every transformation and analysis decision.

## Testing

To run the test suite, use `pytest` from the root directory:

```bash
pytest tests/
```

This runs unit tests covering data loading, cleaning logic, and SQL database interactions.

## CI/CD

This project includes a GitHub Actions workflow defined in `.github/workflows/ci.yml`. It runs automatically on every push and pull request to the `main` branch, performing the following:

1.  **Code Quality:** Runs `ruff` for linting and `mypy` for static type checking.
2.  **Testing:** Executes the full `pytest` suite.
3.  **Packaging:** Uses `pyinstaller` to build platform-specific binaries for Windows, macOS, and Linux, which are available as workflow artifacts.

## File structure

| File | Purpose |
|---|---|
| `main.py` | Entry point |
| `gui.py` | Tkinter GUI |
| `data_loader.py` | CSV → nested-JSON conversion, snapshot save/restore |
| `db_handler.py` | SQL database export (SQLite) |
| `data_cleaner.py` | Date parsing, duplicates, renames, bot exclusion |
| `analytics.py` | Stats, merge, pivot, correlation, custom categorical |
| `audit_log.py` | Append-only audit log |

## Data format

State is persisted as **nested JSON** with the structure `users → posts → interactions` plus a top-level `topics` dictionary and an `orphans` bucket for rows that fail referential-integrity checks. See report Q2a for the rationale.

## Notes
- `POSTS.csv` contains non-UTF-8 bytes; the loader falls back to `latin-1` automatically.
