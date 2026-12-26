# Turso Production Migration Correction Report

Date: 2026-12-27
Project: `D:\CuriousChronicle`
Scope: Fix Render/Turso production migration failure blocking startup (no frontend, dependency, WhiteNoise, or Supabase storage changes)

## 1. Failure

Render production deployment failed during migration before Gunicorn started.

- Failing migration: `ai.0003_remove_ai_image_models`
- Error: `django.db.utils.NotSupportedError: SQLite schema editor cannot be used while foreign key constraint checks are enabled. Make sure to disable them before entering a transaction.atomic() context because SQLite does not support disabling them in the middle of a multi-statement transaction.`
- Raised at: `backend/libsql_turso/schema.py`, line 28 (`DatabaseSchemaEditor.__enter__`)

## 2. Root Cause Audit

### What the code did

- `backend/libsql_turso/schema.py` copied Django's SQLite schema-editor pattern: on `__enter__()` it called `connection.disable_constraint_checking()` (executes `PRAGMA foreign_keys = OFF`, then reads back `PRAGMA foreign_keys`) and raised `NotSupportedError` when the readback still reported FK enforcement enabled.
- `backend/libsql_turso/base.py` `disable_constraint_checking()` only considered the SQLite "inside a transaction" case and returned `False` whenever the FK pragma remained enabled.
- `base.py` always passed sqlite3-only connection kwargs (`detect_types`, `check_same_thread`, `uri`, `factory`, `cached_statements`) to the native `libsql.connect()` except for remote URLs; this made local libsql-file use incompatible with the native libsql client.
- `schema.py` (copied from an older Django SQLite schema editor) referenced `model._meta.index_together` in `_remake_table()`. `index_together` was removed in Django 5.1, so the custom schema editor was not fully compatible with Django 6.0.4.

### Actual Turso/libsql behavior (verified against configured remote Turso DB)

Read-only diagnostics against the configured remote `libsql://` connection (libsql 0.1.11, Django 6.0.4):

- Connection type: native libsql `Connection` (`autocommit=1`, `in_transaction=False`, `isolation_level=DEFERRED`).
- `PRAGMA foreign_keys` returned `1` (ON).
- `PRAGMA foreign_keys = OFF` did **not** take effect (readback remained `1`) even outside a transaction.
- `ROLLBACK` confirmed no active transaction (`cannot rollback - no transaction is active`).
- `PRAGMA defer_foreign_keys` could not be toggled on the remote connection.
- `PRAGMA legacy_alter_table` / `PRAGMA writable_schema` are disallowed by Turso (`SQL not allowed statement`).

Conclusion: the failure was not caused by an open Django transaction. It was caused by the custom schema editor assuming SQLite's ability to toggle `PRAGMA foreign_keys` off. Remote Turso/libSQL (Hrana) keeps FK enforcement ON and does not allow toggling that pragma; the old code treated that as the "inside a transaction" case and raised `NotSupportedError` before any migration operation ran.

### Why only `ai.0003` surfaced

`showmigrations` confirmed all other migrations were already applied; only `ai.0003_remove_ai_image_models` was pending (`[X] 0001_initial`, `[X] 0002_image_jobs`, `[ ] 0003`). The schema editor `__enter__` runs for every migration application, so the pending 0003 was the first migration to hit this backend/Turso incompatibility in the current deployment path.

## 3. Production State / Database Safety

### Pre-change production schema/migration state (read-only)

`python manage.py showmigrations ai` (configured remote DB):

- `[X] ai.0001_initial`
- `[X] ai.0002_image_jobs`
- `[ ] ai.0003_remove_ai_image_models`

Only `ai.0003` was pending across all apps.

### Backup (before any schema change)

A recoverable JSON + schema-SQL backup of the configured Turso database was created before migration:

- Backup path (local, outside repo): `C:\Users\LENOVO\AppData\Local\Temp\opencode\cc_turso_backup_20261227_022225`
- Contents: `manifest.json`, `schema.sql`, one `table__<name>.json` per table (columns + row counts + rows).
- Schema objects captured: 66
- Key table row counts captured:
  - `api_user`: 12
  - `api_profile`: 12
  - `api_post`: 30
  - `api_category`: 8
  - `api_comment`: 0
  - `ai_aigeneration`: 8
  - `ai_aiusagelog`: 8
  - `ai_aiquotacounter`: 3
  - `ai_aigeneratedimage`: 0
  - `ai_aiimagejob`: 0
  - `token_blacklist_outstandingtoken`: 29
  - `token_blacklist_blacklistedtoken`: 1
  - `django_migrations`: 45

No production database was deleted or recreated.

### Destructive operation assessment (reported before execution)

`ai.0003_remove_ai_image_models` performs:

- Remove indexes on `ai_aigeneratedimage` / `ai_aiimagejob`
- Remove `AIImageJob` fields (`generation`, `post`, `user`)
- Delete models/tables `AIGeneratedImage` and `AIImageJob`

Safety evidence before execution:

- `ai_aigeneratedimage` rows: **0**
- `ai_aiimagejob` rows: **0**
- Removed models are the deprecated AI image-generation tables only; no existing blog users/posts/categories/comments/auth/AI text-generation records depend on them.
- Migration removes FK field from `AIImageJob` before deleting `AIGeneratedImage`, so table-drop order is FK-safe.
- No fake migration, no suppression of migration, no DB reset.

## 4. Repository-Controlled Correction

### Changed files

- `backend/libsql_turso/base.py`
- `backend/libsql_turso/schema.py`

### Fix details

`backend/libsql_turso/base.py`

- Added `_is_remote_libsql()` helper (matches configured libsql/Turso/WS/HTTP remote endpoints).
- `get_connection_params()` now uses the helper and always strips sqlite3-only kwargs (`detect_types`, `cached_statements`, `check_same_thread`, `uri`, `factory`) before calling native `libsql.connect()` (native client does not accept them).
- `disable_constraint_checking()` now:
  - attempts `PRAGMA foreign_keys = OFF` and returns success when the pragma is actually disabled;
  - if the pragma cannot be disabled **and** the connection is not in an atomic block **and** the connection is a remote Turso/libsql endpoint, it allows the schema editor to proceed without pretending FK was disabled (`_fk_constraint_checking_disabled=False`). This handles the real Turso restriction while keeping FK enforcement active.
  - if the pragma cannot be disabled inside an atomic block, it still returns `False` so the schema editor raises the normal SQLite safety `NotSupportedError` (no blind suppression).
- `enable_constraint_checking()` only re-enables FK when this backend actually disabled it; otherwise it leaves enforcement unchanged.

`backend/libsql_turso/schema.py`

- Removed obsolete Django `index_together` handling from `_remake_table()` (Django 6.0.4 compatibility). This fixed a local/isolated reproduction failure (`AttributeError: 'Options' object has no attribute 'index_together'`) during table-remake operations.

### What was NOT changed

- No frontend changes.
- No dependency version changes.
- No WhiteNoise/static config changes.
- No Supabase storage implementation changes.
- No migration files edited/rewritten; no fake migration.
- No AI image-generation feature restored.
- No global FK enforcement disable.

## 5. Verification

### Commands / checks executed

- `python -m pip check` (backend venv): **No broken requirements found.**
- `python manage.py check`: **System check identified no issues (0 silenced).**
- `python manage.py showmigrations ai`: confirmed pending `ai.0003` before apply; confirmed applied after apply.
- `python manage.py migrate --plan`: showed only `ai.0003_remove_ai_image_models` planned before apply; `No planned migration operations.` after apply.
- `python manage.py collectstatic --noinput`: **0 static files copied... 362 unmodified, 929 post-processed, 3 skipped due to conflict.**

### Isolated production-clone migration test (local libsql, no production schema mutation)

- Built an isolated local libsql DB, migrated all apps to the same pre-0003 state, and restored production backup data (users/posts/categories/AI/auth/migration records).
- FK check after restore: **no violations**.
- Applied `ai.0003_remove_ai_image_models` on clone: **OK**.
- Post-migration clone verification:
  - `ai_aigeneratedimage` / `ai_aiimagejob` tables removed.
  - `api_user=12`, `api_post=30`, `ai_aigeneration=8`, `ai_aiusagelog=8` preserved.
  - `PRAGMA foreign_key_check`: no violations.

### Remote Turso safety probe (no schema mutation)

Using the fixed backend against the configured remote Turso DB, a schema-editor enter/exit probe (no DDL executed inside) succeeded:

- schema editor entered successfully (previously raised `NotSupportedError`)
- atomic block active inside editor
- `_fk_constraint_checking_disabled=False` (FK not disabled on remote; enforcement preserved)
- exit succeeded; `PRAGMA foreign_keys` remained `1` (ON)

### Production migration result

Applied to configured production Turso DB:

- Command: `python manage.py migrate ai 0003_remove_ai_image_models`
- Result: `Applying ai.0003_remove_ai_image_models... OK`

Post-production verification:

- `showmigrations ai`: `[X] 0003_remove_ai_image_models`
- `migrate --plan`: no planned migration operations
- Dropped tables absent: `ai_aigeneratedimage`, `ai_aiimagejob`
- Data integrity counts preserved:
  - `api_user=12`, `api_profile=12`, `api_post=30`, `api_category=8`, `api_comment=0`
  - `ai_aigeneration=8`, `ai_aiusagelog=8`, `ai_aiquotacounter=3`
  - `token_blacklist_outstandingtoken=29`, `token_blacklist_blacklistedtoken=1`
  - `django_migrations=46` (includes applied `ai.0003`)
- `PRAGMA foreign_key_check`: **no violations**

## 6. Deployment Readiness

- The reported Turso migration blocker is fixed in repository code and the pending production migration has been applied successfully.
- Gunicorn/WSGI import smoke check: `from backend.wsgi import application` loaded successfully (`django.core.handlers.wsgi.WSGIHandler`).
- Render startup command remains `gunicorn backend.wsgi --log-file -` (unchanged). The previous failure occurred before Gunicorn during migration; with `ai.0003` applied and no pending migrations, this blocker is removed.
- Operational note: existing Render Procfile does not explicitly bind `$PORT`; this was pre-existing and not modified (outside reported failure scope).

## 7. Residual Risk / Notes

- Turso remote connections do not allow toggling `PRAGMA foreign_keys`; schema migrations on this backend must therefore be FK-safe. The fix enforces this by keeping the normal failure when inside an atomic block and by running `check_constraints()` on schema-editor exit.
- The local backup is stored in the OS temp location shown above; retain it until production stability is confirmed.
- Do not use fake migrations for this issue; the real migration has been applied and verified.
