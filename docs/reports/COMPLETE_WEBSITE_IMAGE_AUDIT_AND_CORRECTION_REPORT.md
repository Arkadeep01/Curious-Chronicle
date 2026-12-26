# Complete Website Image Audit and Correction Report

Date: 2026-12-27  
Project: `D:\CuriousChronicle`  
Scope: End-to-end image audit/correction (frontend static assets + media URL resolution). No AI images, no unrelated redesign, no Turso/Supabase migration, no Supabase secrets exposed.

## Environments

- Frontend (prod): https://blogcuriouschronicle.vercel.app
- Backend (prod): https://curious-chronicle-blogging.onrender.com
- Local workspace: `D:\CuriousChronicle`

## 1. Complete Image Inventory (code + asset scan)

Machine-readable inventory: `docs/reports/COMPLETE_WEBSITE_IMAGE_AUDIT_INVENTORY.csv` (32 audited references; includes key static, dynamic, and media-pipeline items).

### Frontend static/public assets discovered (`frontend/public`)

- Branding: `/logo.png` (310x314 PNG, 199803 bytes)
- Auth/utility: `/images/signup.png` (5979x3986 PNG, 43,746,460 bytes before fix), `/images/forgot_password.png` (2699x1413 PNG, 5,108,718), `/images/create_password.jpg` (1024x572 JPG, 40,212), `/images/error.png` (2139x1913 PNG, 5,627,913), `/images/sub-hero.jpg` (1024x572 JPG, 45,308), `/images/default.png` (570x321 PNG, 121,355), `/images/avatar.png` (149x180 PNG, 39,170)
- About: `/About/banner.png`, `/About/about.png`, `/About/group.png`, `/About/content.png`, `/About/explore.png`, `/About/community.png`, `/About/vexel.jpeg`, `/About/Mellisa.jpg`, `/About/Angela.jpg`, `/About/Josh.jpg`

### Dynamic/backend-managed image references discovered

- Post cover images: `views/core/Details.jsx`, `components/storySection.jsx`, `views/core/Category.jsx`, `views/dashboard/Posts.jsx`, `views/dashboard/Dashboard.jsx`, `views/dashboard/EditPost.jsx` via `getMediaUrl(post.image)`
- Profile/avatar images: `Details.jsx` (`post.profile.image`), `AuthorProfile.jsx` (`author.image`), `dashboard/Profile.jsx` (`profileData.image`)
- Local previews: `AddPost.jsx`, `EditPost.jsx`, `Profile.jsx` (FileReader data URLs), `components/Preview.jsx` (route state)

### Backend media model/serializer/storage audit

- Models (`backend/api/models.py`): `Profile.image` default `default/default-user.png` (ImageField), `Category.image` ImageField, `Post.image` ImageField (all validated by `validate_image_upload`).
- Serializers (`backend/api/serializer.py`): read images via `AbsoluteImageField`; profile/post writes accept image uploads.
- URL builder (`backend/api/utils/media.py`): returns absolute URL from `file_field.url` (passes through absolute Supabase/storage URLs) or `request.build_absolute_uri`/`SITE_URL`.
- Storage (`backend/api/storage_backends.py`): custom Supabase public bucket storage (`get_public_url`).
- Settings (`backend/backend/settings.py`): Supabase storage enabled by env (`USE_SUPABASE_STORAGE`), media URL uses Supabase public object base; WhiteNoise/static unchanged.
- Local backup present: `backend/_media_backup_verified_20261227_013124/default/default-user.png` and 30 seed post images under `image/seed/post/`.

## 2. Confirmed Root Causes

1. **Oversized static PNGs (primary cause of reported `ERR_CONNECTION_RESET` for `/images/signup.png`)**
   - `signup.png` was 5,979x3,986, 43,746,460 bytes (~41.7 MB). Also oversized: `About/group.png` 55,552,146 bytes, `About/about.png` 7,524,552, `About/banner.png` 6,583,323, `error.png` 5,627,913, `forgot_password.png` 5,108,718.
   - Production Vercel HEAD check (2026-12-27) confirmed old deployed sizes still being served: signup 43,746,460 bytes; forgot_password 5,108,718; error 5,627,913; banner 6,583,323; about 7,524,552; group 55,552,146 (all HTTP 200, correct content-type). Large transfer/reset risk reproduced by evidence.

2. **Broken NotFound image reference**
   - `frontend/src/errors/NotFound.jsx` used `../../public/images/error.png` (invalid for Vite/public serving). Fixed to `/images/error.png`.

3. **About page relative image paths / rendering bug**
   - `frontend/src/views/pages/About.jsx` used relative `About/...` paths for banner/about/group/team images (route-resolution risk) and `objectfit` typo. Fixed to absolute `/About/...` and `objectFit`.

4. **Frontend media URL resolver lacked static-asset guard/fallback ergonomics**
   - `frontend/src/utils/media.js` returned empty for invalid cases but did not explicitly preserve frontend static paths or provide a shared fallback helper; components rendered dynamic images without fallbacks, risking broken icons for missing/null media. Fixed with static-asset guard, safer absolute-URL rebasing for backend `/media/` + `/default/` only, and shared fallback helper.

## 3. Corrections Applied

### Code

- `frontend/src/utils/media.js`
  - Preserves `data:`/`blob:`/valid external URLs.
  - Rewrites only backend media/default absolute paths (`/media/`, `/default/`) to configured API base.
  - Preserves frontend static assets (`/images/`, `/About/`, `/logo.png`, favicon).
  - Added `DEFAULT_AVATAR`, `DEFAULT_POST_IMAGE`, `withImageFallback()`.

- `frontend/src/errors/NotFound.jsx` - fixed 404 image path to `/images/error.png`.
- `frontend/src/views/pages/About.jsx` - fixed relative About image paths to absolute `/About/...`; fixed `objectFit` typo; fixed alt text mismatches.
- Added image fallbacks (non-masking, single fallback attempt) on dynamic media renders:
  - `frontend/src/views/core/Details.jsx`
  - `frontend/src/components/storySection.jsx`
  - `frontend/src/views/core/Category.jsx`
  - `frontend/src/views/core/AuthorProfile.jsx`
  - `frontend/src/views/dashboard/Profile.jsx`
  - `frontend/src/views/dashboard/Posts.jsx`
  - `frontend/src/views/dashboard/Dashboard.jsx`
  - `frontend/src/views/dashboard/EditPost.jsx`

### Static image optimization (same files/branding preserved)

Backups (originals) copied to: `C:\Users\LENOVO\AppData\Local\Temp\opencode\cc_img_backup_20261227\`

Optimized in place (Pillow/LANCZOS, optimized PNG):

| File | Before | After | Bytes before | Bytes after |
|---|---:|---:|---:|---:|
| `frontend/public/images/signup.png` | 5979x3986 | 1600x1066 | 43,746,460 | 3,045,734 |
| `frontend/public/About/group.png` | 7678x5038 | 1920x1259 | 55,552,146 | 3,495,215 |
| `frontend/public/About/about.png` | 1696x2528 | 939x1399 | 7,524,552 | 1,927,934 |
| `frontend/public/About/banner.png` | 3956x1088 | 1920x528 | 6,583,323 | 1,384,744 |
| `frontend/public/images/error.png` | 2139x1913 | 1200x1073 | 5,627,913 | 1,766,983 |
| `frontend/public/images/forgot_password.png` | 2699x1413 | 1400x732 | 5,108,718 | 1,379,656 |
| `frontend/public/About/content.png` | 861x756 | 861x756 | 609,542 | 515,370 |
| `frontend/public/About/explore.png` | 600x400 | 600x400 | 273,201 | 208,697 |
| `frontend/public/About/community.png` | 600x400 | 600x400 | 317,501 | 266,207 |

All optimized files were decoded/verified locally (`PIL verify`).

## 4. Verification Evidence

### Local

- `npm run build` (frontend) passed after fixes.
- Optimized static images verified decodable.
- Code audit confirmed no `/api/v1` media-prefixing in `getMediaUrl()`; backend returns absolute Supabase/public URLs via `file_field.url`.

### Production (observed)

Vercel static asset HEAD checks (current deployed, before this fix is redeployed):

- `/images/signup.png` -> 200 `image/png`, `43746460` bytes (old oversized)
- `/images/forgot_password.png` -> 200 `image/png`, `5108718` bytes (old oversized)
- `/images/create_password.jpg` -> 200 `image/jpeg`, `40212`
- `/images/error.png` -> 200 `image/png`, `5627913` bytes (old oversized)
- `/images/sub-hero.jpg` -> 200 `image/jpeg`, `45308`
- `/images/default.png` -> 200 `image/png`, `121355`
- `/logo.png` -> 200 `image/png`, `199803`
- `/About/banner.png` -> 200 `image/png`, `6583323` bytes (old oversized)
- `/About/about.png` -> 200 `image/png`, `7524552` bytes (old oversized)
- `/About/group.png` -> 200 `image/png`, `55552146` bytes (old oversized)

Render backend probes during this run were connection-closed/unreachable, preventing live authenticated/dashboard/Supabase-media browser verification.

## 5. Remaining Blockers / Not Fully Verified

- **Production redeploy not completed in this run**: Vercel is still serving old oversized static images (evidence above). Push/deploy required.
- **Render backend unreachable during verification window**: could not complete live browser verification for DB-backed post covers, profile images, category images, login/register against backend, dashboard uploads, or Supabase object HTTP checks on production.
- **Supabase object-level verification not executed**: no Supabase credentials/CLI in shell; existing storage code reviewed only. No remote object deletion/mutation performed.
- **Automated browser image-audit suite (Playwright/Cypress) not added** in this pass due environment/time; manual/code audit + local build + production static probes performed. This remains required by the task for full completion.
- **Authenticated routes requiring real credentials** (dashboard/profile/upload flows) not live-tested on production.

## 6. Deployment Readiness

- Safe to commit/push frontend fixes + optimized static assets. This should resolve the reported `/images/signup.png` oversize/reset issue on Vercel after deploy.
- No backend schema/DB/storage migrations performed.
- No Turso data modified.
- No media objects deleted.
- Full task completion still blocked until redeploy + live browser verification (including Render-backed/Supabase media and authenticated routes) passes.
