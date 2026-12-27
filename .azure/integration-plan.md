# Integration hand-off

- **Architecture:** single-process Streamlit MVP; no separate HTTP backend, web frontend package, mock API, or app-specific API routes.
- **Backend/UI project:** repository root (`app.py`, `miyar/`).
- **Run:** `python -m streamlit run app.py` (default port 8501).
- **Health probe:** `GET /_stcore/health` (Streamlit server health; no business API endpoints).
- **Build / verification:** `python -m compileall -q app.py miyar`; `python -m pytest -q`.
- **Data seam:** `miyar/repository.py` (`Repository` contract, `SQLiteRepository` local adapter); replace adapter there for future PostgreSQL.
- **Database:** local SQLite (`MIYAR_DATA_DIR/miyar.sqlite3`); schema initialized by repository DDL. No PostgreSQL migration framework is configured or needed for this local MVP. Do not add seed data.
- **Frontend data wiring:** Streamlit pages call the analysis functions and repository directly; no mock client/data files exist. Validated datasets and mappings are stored per account in SQLite; analysis uses the user's active dataset.
- **Payment file storage:** private local `MIYAR_DATA_DIR/receipts/`; receipt state and subscription state remain separate.
- **Services:** one Essential service, Python/Streamlit. Plotly/Pandas/NumPy/reportlab are in-process dependencies.
- **Shared types:** no cross-service shared package.
