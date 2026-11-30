# R4a — Toolkit breadth test on the Oracle APEX 26.2 sample applications

Status: in progress (started 2026-11-12). Owner decision 2026-11-12: use the official sample applications to test the
toolkit before the first real application (FRITS, R4), and install 1–2 of them in the KCSI workspace on
oracleapex.com for parity tests.

## Why

The pilot (170134) proved the method on one small application. The sample applications are 29 real APEX 26.2
applications written by Oracle, in the same split SQL export format, with their DDL and sample data carried as
supporting objects. They need no owner input and contain no company data, so they show where the toolkit breaks
before a real application does.

They do **not** replace FRITS: they have no real business rules, no real data volume and no owner sign-off.

## Source

| | |
|---|---|
| Repository | `oracle/apex`, branch `26.2`, folder `sample-apps` |
| Commit | `244dd3691fa5c2897a069fc912b149b9c2853679` (2026-10-24) |
| Format used | `sql/<app>.zip` (split SQL export); the APEXlang folders are not used yet |
| Applications | 29; 27 carry supporting objects (`apex-pwa-reference` and `ux-pattern-catalog` do not) |

The exports are kept outside this repository, like every other source export.

## Procedure (per application)

```bash
tools/apex2next inventory          EXPORT/fNNNN --out APP/ui
tools/apex2next supporting-objects EXPORT/fNNNN --out WORK/so          # new in R4a
tools/apex2next schema-plan        WORK/so/install.sql --apex-export EXPORT/fNNNN/application --out APP/db
psql -f APP/db/0001_schema.sql ; psql -f APP/db/0003_deferred_views.sql  # disposable database
tools/apex2next catalog            --database-url URL --out APP/db/target-catalog.json
tools/apex2next generate           APP --init-map ; tools/apex2next generate APP
tools/apex2next scoreboard         APPS/* --out scoreboard.md            # new in R4a
```

## Baseline (2026-11-12, generator as of R3)

Every step ran on all 27 applications without a crash:
- supporting objects decoded in 27 of 27;
- schema plan written in 27 of 27, and the migrations applied on PostgreSQL 16 in 27 of 27 (after the fix below);
- `generate` ran in 27 of 27.

| | Result |
|---|---|
| Tables converted | 167 of 175 (the rest use Oracle-only types: `SDO_GEOMETRY`, `VECTOR`, JSON duality) |
| Pages generated or provided | 65 of 740 (9%) |
| Report regions generated | 92 of 1,135 (8%) |
| LOVs generated or provided | 82 of 125 |

Full table: [r4a/scoreboard-baseline.md](r4a/scoreboard-baseline.md).

The pilot had 79% of its pages generated. The sample applications are feature showcases, so this baseline is
pessimistic for a business application. The order of the gaps is still the useful result:

| Gap | Size in the 27 applications |
|---|---|
| Region type without a generator | 830 regions. The most common are lists (126 pages), display selectors (125), Interactive Grid (61), charts (40), calendars (25) and content rows (49) |
| Page with static content only | 130 pages |
| Classic report or Cards outside a faceted search | 35 and 20 pages with only that region |
| Query not translated safely | 189 regions. Main causes: calls to PL/SQL packages (`EXP009`, `EXP010`), objects outside the plan such as APEX views and collections (`EXP020`), `SELECT *` (`GEN013`), PL/SQL function body returning SQL (`RGN007`) |
| Data and business logic in PL/SQL | sample data packages and audit triggers in almost every application; these remain WP9.4-style service work |

## Defects found and fixed

| Defect | Fix |
|---|---|
| The DDL of an application inside its supporting objects could not be read | New `supporting-objects` command. It decodes the install scripts (string literals, `wwv_flow.LF`, `UNISTR(...)` over concatenations) without executing anything, in install order, with conditions and hashes |
| `COMMENT ON VIEW` was written for a view that is not emitted, so the migration failed (`image-support-rte`) | A comment now goes with the migration that creates its object; none for a view that is not emitted |

## Step 1: page composer (2026-11-12)

The R3 generator only knew whole-page patterns. Most sample pages instead combine a few simple regions, so the
generator now also **composes a page region by region**:

| Region | Rendered as |
|---|---|
| Static content | Text and an allowlist of tags (paragraphs, lists, headings, tables, links). Scripts, frames, images and all attributes are dropped; links go only to generated pages or to `https://` |
| List (shared component) | Linked list with descriptions; a link to a page that is not generated is shown as text |
| Classic report, Interactive Report, Cards | The R3 region sources, now also for regions on a table (`query_type` TABLE) |
| Display selector, breadcrumb | Not rendered (the shell shows the breadcrumb) |
| Region condition "item is null / not null" | Rendered conditionally |
| Button that opens a page | Link, with its condition and authorization scheme |

Rules that keep this safe:
- A region the composer cannot render, or with any other display condition, keeps the **whole page manual**.
- A button that needs server logic is **left out and reported**; the page is then `PARTIAL`.
- A query may bind only **hidden items of its own page** (sent as `item.<NAME>`, as APEX sets them from the URL) and
  `APP_USER` (always the signed-in user). Any other bind keeps the region manual (`GEN016`).
- The generator **never overwrites a hand-written page**. A page can be kept manual with `"manual": true` in
  `ui/app-map.json`; the pilot marks pages 100 and 302 this way.

| | Baseline | After step 1 |
|---|---|---|
| Pages generated or provided | 65 of 740 (9%) | 199 of 740 (27%) |
| Report regions generated | 92 of 1,135 (8%) | 208 of 1,135 (18%) |

Full table: [r4a/scoreboard-composer.md](r4a/scoreboard-composer.md). The pilot is unchanged: tests 63/63,
e2e 12/12, J-01…J-05 PASS.

## Step 2: runnable project, native form DML, authorization rules (2026-11-12)

| Addition | What it does |
|---|---|
| `apex2next new APP --oracle-schema S` | Copies `templates/app` (the pilot shell without anything of the pilot) into the application directory: sign-in with local accounts, generic page layer, components, migrations of the accounts schema. The runtime packages are packed into `vendor/` with a content hash in the file name, so the application depends on a fixed copy and not on this checkout. Existing files are never overwritten |
| Native form DML | A form on a table with a native DML process, no PL/SQL process after submit and no unconverted trigger on its table is created, updated and deleted by the runtime (`insertRow`, `updateRow`, `deleteRow` with the lost-update checksum). Otherwise `GEN009` stays and says why |
| Authorization schemes | `security-schemes.generated.ts` proposes a rule per scheme: `return true` -> allow; "is in role or group" -> roles in `iam.account_roles` (granted with `accounts.mjs grant`); "rows returned" with only `:APP_USER` -> translated SQL. Any other scheme denies access until a developer writes its rule in `security.ts` (`GEN010`) |
| Login and home page | The login page items and button come from the export (`LOGIN_PAGE`); the home page is the application's home URL; when it is not generated, a placeholder lists the menu |
| Key default `TO_NUMBER(SYS_GUID(), 'X...X')` | New rule `EXP022`: `guid_number()`, a random 128-bit integer, created by the migration that uses it (8 of the 27 applications) |
| Yes/No, radio group, popup LOV items | Shown as select lists with the same values (`GEN024`, to review); file upload and other item types are reported (`GEN023`) |
| `apex2next smoke APP --database-url URL` | Signs in with a fresh local account, changes the temporary password, opens every generated page and runs one create / edit / delete through a form |

Result on **Forms Patterns** (7310), converted outside the repository with only toolkit commands: the four
tables and their data model migrate automatically, 6 of 11 pages are generated (5 pages need their own work:
the advanced form, the attachment form with its PL/SQL, the content-row report, the editable grid, the file page),
and `apex2next smoke` passes 9 of 9 checks, including a category created, edited and deleted through the generated
form.

Across the 27 applications: 7 of 28 generated forms run on native DML (the rest wait on trigger conversion, the
next step), and 14 of 18 authorization schemes get a rule. Pages: 196 of 740; composed pages that compute their
content before display are now honestly left manual. Table: [r4a/scoreboard-step2.md](r4a/scoreboard-step2.md).

## Step 3: trigger conversion (2026-11-12)

All 60 triggers in the 27 applications are BEFORE ROW insert/update triggers. Most of them stamp audit columns,
fill a key, count a row version or upper-case a code. `schema-plan --convert-triggers` now writes those as
PL/pgSQL trigger functions in the schema migration (module `trigger_conversion`); the switch is off by default, so
an application whose trigger logic was rebuilt by hand (the pilot, WP9.4) keeps its plan unchanged.

| Part | Rule |
|---|---|
| Converted subset | `BEFORE ... FOR EACH ROW [WHEN (...)]`, body `BEGIN ... END` without DECLARE/EXCEPTION, made of `:NEW.col := expr`, `SELECT expr INTO :NEW.col FROM [SYS.]DUAL`, `IF/ELSIF/ELSE`, `NULL`, `RETURN`, `RAISE_APPLICATION_ERROR(-20nnn, msg)`. Expressions go through the registered expression rewrites; any MANUAL finding (package call, Oracle-only function, other bind, package variable) keeps the whole trigger manual (`TRC006` with the reason) |
| APEX user | `V('APP_USER')`, `SYS_CONTEXT('APEX$SESSION','APP_USER')`, `APEX_APPLICATION.G_USER`, `WWV_FLOW.G_USER`, `:APP_USER` -> `apex_app_user()`, which reads `app.username`, set by the runtime per transaction (`TRC002`). Oracle `USER` -> `upper(current_user)` (`TRC003`) |
| Errors | `RAISE_APPLICATION_ERROR` -> `RAISE EXCEPTION` (SQLSTATE P0001, DETAIL `ORA-20nnn`); the runtime shows `ORA-20nnn: message` (`TRC005`; the exact APEX text is to be confirmed in the parity journeys) |
| Data migration | Every generated trigger returns at once while `apex2next.loading` is `on`; `load-data` / the snapshot loader set it, so migrated rows keep their source keys and audit values |
| Native form DML | Only tables with an unconverted trigger block it; converted tables are written by the runtime and the trigger does the rest |

Result: 45 of 60 triggers converted (15 stay manual: package calls such as `DBMS_LOB`, `APEX_MARKDOWN`,
`DBMS_RANDOM`, `TO_CHAR` with Oracle formats, a DECLARE block, sequences of objects that are not emitted). Every
generated migration still applies on PostgreSQL 16 (27/27), and each converted trigger was fired once on a scratch
copy (40 ran; 5 inserts hit CHECK constraints of the synthetic test row, not the trigger). Forms on native DML:
**17 of 28** (was 7).

Found and fixed while running **Sample Master Detail** (7860) end to end:
- `guid_number()` returned a numeric with 16 decimal places (`...178.0000000000000000`); it now returns scale 0,
  so keys look like the Oracle NUMBER keys.
- LOVs ordered by a column they do not show (`order by display_order`) were manual (`RGN011`); with the target
  catalog they are now generated (`orderBy: 'o'`, the order columns carried in the derived table). LOVs 86/125.
- A form page with a select item whose LOV is still manual crashed when opened; it is now left manual (`GEN025`)
  and not linked to. Pages 192/740: the four pages that would have failed are no longer counted.
- `apex2next new` reports a migration copy that differs from the current schema plan instead of silently keeping it.

Sample Master Detail on PostgreSQL: `apex2next smoke` 14/14 (all generated pages open); through the API a project
and a task are created, the project edited and deleted (its tasks cascade), with keys, `CREATED_BY` / `UPDATED_BY`
and upper-cased status codes set by the converted triggers; the STATUS LOV lists in `display_order`.
Forms Patterns stays at smoke 9/9. Table: [r4a/scoreboard-step3.md](r4a/scoreboard-step3.md).

## Step 4: read-only Interactive Grids (2026-11-22)

The 27 applications have 71 Interactive Grids; 28 are read-only (`p_is_editable=>false`), and all 28 are
SQL-backed. In the export, editability sits on `create_interactive_grid`, which follows its region's
`create_page_plug`; visibility, position and sort of each column sit in the grid's PRIMARY default report
(`create_ig_report` -> `create_ig_report_view` -> `create_ig_report_column`).

| Part | Rule |
|---|---|
| Inventory | `IG` component per grid (is_editable, toolbar, pagination, download); region columns carry item type, heading, alignment, format mask, data type and their PRIMARY report settings (visible, position, sort order/direction) |
| Generated | Only grids with `is_editable` explicitly false whose shown columns are plain values (text, number, date picker, display only, textarea). The source goes through the region SQL translator like an IR; hidden columns (item type hidden or not visible in the default report) are selected but never shown or searchable |
| Runtime | Region kind `IG`: columns and the multi-column default sort come from the generated source; it renders like an IR (toolbar search, column sort, 50 rows per page). A user sort replaces the whole default order |
| Manual | Editable grid or missing `create_interactive_grid` (`GEN026`); a shown column with an LOV display value, link, HTML expression, checkbox or timestamp (`GEN027`). `GEN028` (assisted) lists what is not converted: actions menu, saved reports, charts, download, row selection, scroll paging |
| Reviewed maps | A region without a key in a reviewed `ui/app-map.json` is now a finding (`GEN029`) instead of a stop; `generate --update-map` adds missing page/region entries and keeps the existing ones |

Result: 9 of 71 grids generated (19 are editable; the other read-only ones show LOV display values, links,
checkboxes or HTML). Pages 200/740 (was 192), regions 217/1135 (was 208). Open items rose to 2447 manual because
each unconverted grid column is now named instead of one finding per grid. Sample Interactive Grids on
PostgreSQL: `apex2next smoke` 15/15; through the API the Basic Reporting grid sorts by its default report
(job ascending, then hire date descending), searches case-insensitively and re-sorts on request.
Table: [r4a/scoreboard-step4.md](r4a/scoreboard-step4.md).

Draft PR #4 (read-only IG, opened 2026-11-14) was not merged: it read `p_is_editable` from `create_page_plug`, so
on the real exports every grid stayed manual (0 of 71), it only accepted table-backed grids (all 28 read-only
grids are SQL-backed), and it added an unused grid write path. The column metadata idea is kept here; the PR is
closed with a note (owner decision 2026-11-22). Its row-security note is right in one point, recorded for FRITS:
neither APEX nor the runtime restricts rows per user unless the application does, so row rules are never guessed.

## Parity: Forms Patterns FP-01 (2026-11-30)

First parity journey against an installed sample app (26200): report, search, sort, reset, required check,
create, duplicate name, edit, delete. 8 of 9 steps and the final state are equal; the duplicate-name step shows
the database's unique-constraint error instead of the page's NOT EXISTS validation message, because such
validations are not generated yet. Also seen: no Cancel button on the create form. Details and scripts:
[r4a/parity-fp01/README.md](r4a/parity-fp01/README.md).

## Applications chosen for installation and full conversion

| Application | Pages | Why |
|---|---|---|
| Sample Master Detail (7860) | 33 | Forms, master-detail with Interactive Grid, classic reports: the patterns of a request application |
| Forms Patterns (7310) | 11 | Forms, file attachment, editable grid; small enough to convert completely |

Brookstrut (48 pages) was the first proposal but is mostly reports and charts. It stays a candidate for the
performance test because it generates its own data.

Object names do not clash with the pilot (`EBA_DEMO_MD_*`, `SFM_*` against `APX_DEMO_*`).
Installed 2026-11-12 from the App Gallery of oracleapex.com, workspace KCSI (schema WKSP_KCSI), with the
supporting objects and sample data (checked read-only in SQL Commands):

| Application | App ID in KCSI | Pages | Sample data |
|---|---|---|---|
| Oracle APEX Forms Patterns | 26200 | 12 | SFM_EXPENSE_CATEGORIES 6, SFM_EXPENSE_REPORTS 7, SFM_EXPENSE_REPORT_LINES 16, SFM_EXPENSE_RECEIPTS 4 |
| Sample Master Detail | 204850 | 34 | EBA_DEMO_MD_PROJECTS 5, _TASKS 45, _MILESTONES 12, _TEAM_MEMBERS 12, _COMMENTS 11, _TASK_TODOS 9, _TASK_LINKS 7, _STATUS 3 |

## Consolidation of draft PRs #2 and #3 (2026-11-12)

The R2 shared-runtime and R3 UI-generator drafts were reviewed against this branch; the pieces it lacked
(trim_spaces handling, safe report paging, hidden-column sort refusal, session issue-time and lifetime checks)
are now in `@apex2next/runtime-api`. Details and what was not ported: [r4a/pr2-pr3-consolidation.md](r4a/pr2-pr3-consolidation.md).
