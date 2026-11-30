# R4a parity: Forms Patterns FP-01 Simple Form (2026-11-30)

Source: APEX app **26200** (Oracle APEX Forms Patterns 26.2.0) on oracleapex.com, workspace KCSI. Target: the
same application converted with the toolkit only (`inventory`, `schema-plan`, `generate`, `new`), runtime at
71b6493, PostgreSQL 16. Test records start with `R4A-PARITY-`; by owner decision they stay in app 26200.

| File | What |
|---|---|
| `s0.json` | Start state read in SQL Commands (read-only): the 6 categories, row counts, NLS facts |
| `apex-observations-fp01.json` | What APEX showed at each step (rows, range, messages, confirm text, form) |
| `journey_fp01.py` | Same steps on the converted app (Playwright, local account) -> `target-fp01.json` |
| `compare.py` | Step-by-step comparison; strips the edit-icon cell and APEX's "1 error has occurred" header |

Steps: A1 report default, A2 search `tr`, A3 sort Category descending, A4 reset, B1 create with an empty name,
B2 create `R4A-PARITY-Taxi`, B3 create the same name again, B4 edit it (description, Active No), B5 create and
delete `R4A-PARITY-Delete`; then the final table state.

## Result: 8 of 9 steps equal, final state equal

| Step | Result |
|---|---|
| A1–A4 report, search, sort, reset | equal (rows, order, row range) |
| B1 empty name | equal: `Category Name must have some value.` |
| B2, B4, B5 create / edit / delete | equal: `Category saved.` after each, same rows; delete confirm text equal (`Delete this record and its dependent sample records?`) |
| **B3 duplicate name** | **differs**: APEX shows its validation `A category with this name already exists. Choose another name.`; the target shows the database error `ORA-00001: unique constraint (WKSP_KCSI.SFM_EXPENSE_CATEGORIES_UK1) violated ...`. Cause: page validations of type NOT EXISTS (SQL with item binds) are not generated yet |
| Final state | equal: 7 categories, `R4A-PARITY-Taxi` with Active N |

Other differences seen (not data or messages):
- Create form: APEX has a **Cancel** button (closes the dialog through a dynamic action); the target form has none.
- Active: APEX shows a switch; the target a Yes/No select (GEN024, known).
- Row keys differ (GUID numbers on both sides, generated independently); not compared.

Snapshot query note: the generated `snapshot_apex_workshop.sql` failed with ORA-40478 because a Forms Patterns
row is longer than 4000 bytes as JSON (reports or report lines); for this journey only the categories rows were
read. The query header already warns about this; a split query per table is still to do.
