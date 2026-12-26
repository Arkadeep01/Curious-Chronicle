# Supabase Media Migration Report

Date: 2026-12-27
Project: CuriousChronicle

## 1. Previous R2 blocker and resolution
- Previous blocker (see prior audit): persistent remote media storage was not configured; media existed only on local filesystem and DB stored path references.
- R2 implementation prepared earlier was blocked because R2 credentials were unavailable.
- Resolution: switched to **Supabase Storage (free plan)** using credentials already configured in `backend/.env` (not printed). Supabase bucket connectivity was previously verified by the user and re-verified during migration.

## 2. Storage architecture (final)
- **Database:** Turso/libsql only (unchanged).
- **Media storage:** Supabase Storage bucket `curiouschronicle-media` (public, image/*, 4 MiB limit as provided).
- **Django integration:** custom `api.storage_backends.SupabaseStorage` (Django `Storage` API: save/open/exists/delete/size/url). Configured via `STORAGES["default"]` when `USE_SUPABASE_STORAGE=True`.
- **Static files:** WhiteNoise unchanged (`STORAGES["staticfiles"]`).
- **URL resolution:** `build_media_url` returns absolute storage URL; Supabase public URLs are returned directly. Frontend consumes backend API URLs (no frontend asset changes).
- **Media path strategy:** preserved existing relative keys (`image/seed/post/...`, `default/default-user.png`) so DB references did not require rewrites.

## 3. Modified / removed configurations
- Modified: `backend/backend/settings.py` (removed R2 config block; added Supabase-gated storage config; removed `storages` app).
- Added: `backend/api/storage_backends.py` (Supabase Django storage backend).
- Modified: `backend/.env.example` (Supabase placeholders; removed R2/Cloudinary example refs).
- Modified: `backend/requirements.txt` (added `supabase==2.34.3`; removed unused `boto3`/`django-storages`).
- Not changed: Turso DB settings, frontend assets/public dirs, static file config, post content.

## 4. Local/remote media inventory
- Local files inventoried before migration: **32** total (7,779,722 bytes)
  - 30 DB-referenced blog cover images (`backend/media/image/seed/post/*.jpg`)
  - 1 unreferenced image (`crispr-and-the-future-of-medicine.jpg`)
  - 1 default avatar (`default/default-user.png`)
- Remote upload result: **32 uploaded, 0 skipped, 0 mismatches**.

## 5. Integrity verification (SHA-256)
- Method: upload local file to Supabase (same relative key), download remote object, compare SHA-256 + size.
- Result: **32/32 OK**.
- Bucket constraints check: all files < 4 MiB; all image/* MIME.

## 6. DB reference verification
- Posts: 30 active posts present; all image fields point to existing relative keys.
- No post/category/profile DB references pointed to `crispr-and-the-future-of-medicine.jpg` (0/0/0).
- No DB reference rewrites needed.

## 7. API / app verification
- Storage API smoke (isolated temp object): save/open/exists/size/url/delete PASS.
- `GET /api/v1/post/lists/?page=1&page_size=50` -> 200, 30 posts, all image URLs Supabase.
- Public HTTP checks: 30/30 post images returned HTTP 200 with image content type; default avatar 200 image/png.
- Detail endpoint: returns Supabase image URL.
- Local media directory temporarily moved to backup: app still returned Supabase URLs and images loaded (PASS).
- Backend restart smoke (`runserver --noreload`): API 200.
- Frontend tests: `npm run test` PASS (5 files, 55 tests).
- Backend `manage.py check`: PASS.
- Backend `manage.py test api`: failed to start due libsql_turso test DB connection error (`detect_types`) in this environment (not media-migration-related).

## 8. Safe local cleanup
- Backup created before deletion: `backend/_media_backup_verified_20261227_013124` (outside `backend/media`, 32 files).
- Deleted after verification: 32 local media files, 7,779,722 bytes.
- Retained: empty `backend/media/` directory; backup retained.
- `crispr-and-the-future-of-medicine.jpg` removed locally only after no-DB-reference check + backup + remote verification.

## 9. Deployment / environment requirements
Required env vars (server-side only, no secrets in git/frontend):
- `USE_SUPABASE_STORAGE=True`
- `SUPABASE_URL=https://<project-ref>.supabase.co`
- `SUPABASE_SECRET_KEY=<secret/service-role key>`
- `SUPABASE_STORAGE_BUCKET=curiouschronicle-media`

Operational requirements:
- Install `pip install -r backend/requirements.txt` (includes `supabase==2.34.3`).
- Bucket must exist, be public (or URL strategy adjusted), allow image/* and sufficient size limit.
- Keep Turso DB config unchanged.

## 10. Backup / rollback
- Local backup: `backend/_media_backup_verified_20261227_013124` (restore by copying contents back to `backend/media/`).
- Rollback to local storage: set `USE_SUPABASE_STORAGE=False` (and ensure local media restored), restart backend. DB references remain compatible because keys were preserved.
- No destructive DB migrations applied during this task.

## 11. Outstanding issues
- `crispr-and-the-future-of-medicine.jpg` was unreferenced by DB but existed locally; it was backed up and also uploaded to Supabase. Consider deleting remote object if not wanted (not deleted automatically).
- Backend automated API tests could not execute under libsql_turso test DB setup in this environment.
- If future uploads need >4 MiB or non-image types, bucket policy and validation must be updated together.
