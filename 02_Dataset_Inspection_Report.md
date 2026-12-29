# Step 1.3 — Environment & Dataset Inspection Report

## Toolchain Detected on This Machine
| Component | Status | Version / Details |
| --- | --- | --- |
| Node.js | Available | `v22.20.0` |
| npm | Available | `10.9.3` |
| Python | Available | `3.11.1` |
| pip | Available | Installed |
| Git | Available | `2.54.0.windows.1` |
| Docker | **Not installed** | Use hosted PostgreSQL or local SQLite dev mode |
| PostgreSQL (`psql`) | **Not installed** | Target PostgreSQL in SQLAlchemy/Alembic; use SQLite locally |

## Uploaded Source Files Inspected
- `media_1797960512490_9db0376d.pdf` — 10-page Grievance360 AI Build Specification (read completely).

## Official CSV Dataset Status
| File Name | Status | Headers Found | Row Count |
| --- | --- | --- | --- |
| `department_directory.csv` | **MISSING** | N/A | 0 |
| `grievance_category_master.csv` | **MISSING** | N/A | 0 |
| `mock_grievance_history.csv` | **MISSING** | N/A | 0 |

## Strict Data Integrity Policy
- Do **not** invent official column names, category labels, sensitivity/identity-hiding flags, SLA values, or department mappings.
- Keep untouched official originals in `data/raw/`.
- Validate missing values, duplicates, invalid department references, and malformed categories before importing.
- Import **departments** and **categories** before dependent historical cases and grievances.
- Clearly label any synthetic test/demo records with `is_demo = true` / `[DEMO]`.

## Next Action When CSVs Arrive
Place the 3 CSV files in `data/raw/` and run:
```powershell
python inspect_datasets.py
```
