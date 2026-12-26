# Database & Media Storage Audit (Updated)

Date: 2026-12-27
Status: **Migration verified and local redundant copies cleaned (with backup).**

## Summary
- Turso/libsql remains the application database. No DB reset, no post/user/category duplication.
- Persistent media storage is now configured as **Supabase Storage** (`curiouschronicle-media`, public bucket) via a Django custom storage backend (`api.storage_backends.SupabaseStorage`).
- All 32 existing local media files were uploaded to Supabase and SHA-256 verified by downloading remote copies.
- All 30 blog cover images resolve to Supabase public URLs and return HTTP 200 with image content types.
- Local redundant media copies were deleted only after verification and after creating a recoverable backup.

## Database verification (Turso/libsql)
- Posts: **30** (all Active, complete, image references present).
- Categories: **8**.
- Missing/incomplete/duplicate post records: **0**.
- DB image references kept as existing relative paths (no unnecessary rewrites). Example: `image/seed/post/<slug>.jpg`, `default/default-user.png`.

## Media inventory / migration
- Local media files found before migration: **32**
  - 30 DB-referenced post images
  - 1 unreferenced local image: `crispr-and-the-future-of-medicine.jpg`
  - 1 default avatar: `default/default-user.png`
- Uploaded to Supabase: **32/32**
- SHA-256 remote-vs-local verification: **32/32 OK, 0 mismatch**
- Files over 4 MiB: **0** (largest 491,062 bytes)
- Non-image MIME: **0**

## Runtime verification
- Django storage (Supabase) save/open/exists/size/url/delete: **PASS** (isolated temp object).
- API list (`/api/v1/post/lists/?page=1&page_size=50`): **200**, 30 results, all image URLs Supabase.
- Public HTTP check for 30 post images: **30/30 HTTP 200 image/** content type.
- Default avatar URL: **HTTP 200 image/png**.
- Detail API: image URL resolves to Supabase.
- Local `backend/media` temporarily moved: app/API still served Supabase URLs and images (PASS), then restored.
- Backend restart (`manage.py runserver --noreload`): API responded 200 (PASS).
- Post-cleanup API/image verification: **30/30 OK**.

## Local cleanup
- Recoverable backup (outside cleaned dir): `backend/_media_backup_verified_20261227_013124` (32 files).
- Deleted local media copies after verification: **32 files, 7,779,722 bytes**.
- Remaining files in `backend/media`: **0** (directory retained).
- `crispr-and-the-future-of-medicine.jpg`: no Post/Profile/Category DB references; uploaded+verified+backed up; removed from local media.

## Notes / constraints
- No Turso reset/migration to Supabase DB. No frontend public/assets changes. No secrets exposed.
- `default/default-user.png` (actual codebase default) preserved/migrated; no `default-image.png` file existed in codebase.
- Backend automated test suite (`manage.py test api`) could not run due to local libsql_turso test DB connection error (`detect_types` kwarg) — environment/backend limitation, not caused by media migration.
