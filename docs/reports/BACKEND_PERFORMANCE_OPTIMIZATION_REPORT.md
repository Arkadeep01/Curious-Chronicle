# Backend Performance Optimization Report

Date: 2026-12-27 (local workspace)
Scope: Django backend / Turso DB / media delivery (no frontend code changes)

## 1. Verified root causes

Baseline was measured against the running backend with the real Turso/libsql database (`.venv` Python, Django test client + live local requests).

### Primary bottleneck (confirmed)
- **`GET /api/v1/post/lists/?page=1&page_size=50`**
  - Before optimization (measured): **~9,000–29,000 ms** per request, **93 SQL queries**, **~28.7 KB** response.
  - Query profile showed classic N+1 fan-out:
    - 30x `api_user` fetches (profile.user accessed per row)
    - 30x post-count queries (`api_post` count per author/profile)
    - 27x category post-count queries (`api_post` count per category)
  - Root cause: nested serializers (`PublicProfileSerializer.post_count`, `CategorySerializer.post_count`) executed per-row COUNT queries; `profile__user` was not selected; list payload included heavy fields (`description`, full `comments`) not needed by the homepage list.

### Secondary bottlenecks (confirmed / addressed defensively)
- Remote Turso/libsql per-query network round trip dominates cold latency (each query is a remote round trip).
- No response caching for anonymous public list endpoints.
- No HTTP compression middleware enabled.
- DB config had no explicit connection options for the Turso branch.

### Not reproduced as a code defect in this pass
- `docs/audits/RENDERING_PERFORMANCE_AUDIT.md` was not present in the workspace; audit actions were taken from the task instructions.
- No frontend changes were made.

## 2. Changes implemented

### API / ORM (P0)
- `backend/api/serializer.py`
  - Added `PostListSerializer` (lightweight list serializer) that omits `description` and `comments` but preserves fields used by existing frontend list views (`id,title,image,status,tags,views,slug,date,Likes,user_has_liked,user_has_bookmarked,profile,category,user`).
  - Kept full `PostSerializer` for detail endpoint (still returns `description` and `comments`).
  - Made `CategorySerializer.get_post_count`, `PublicProfileSerializer.get_post_count`, and `ProfileSerializer.get_post_count` use precomputed annotations/context maps when available (fallback to DB query for non-list contexts).
  - `user_has_liked` / `user_has_bookmarked` now use prefetched/context IDs to avoid per-row exists queries.

- `backend/api/views.py`
  - List endpoints now use `PostListSerializer` + optimized queryset:
    - `PostListAPIView`
    - `PostCategoryListAPIView`
    - `DashboardPostList`
  - Added `_post_list_queryset()` with `select_related("user","profile","profile__user","category")`, `prefetch_related("Likes")`, `defer("description")`, and stable ordering.
  - Added batched context resolver (`_post_list_context`) that computes per-page:
    - active post counts by user (1 query)
    - active post counts by category (1 query)
    - bookmarked post IDs for authenticated user (1 query, scoped to page IDs)
  - Category list annotated with `active_post_count` in SQL (single query).
  - Added anonymous-only response caching for public list endpoints (post list, category-post list, category list) keyed by full path + cache version.
  - Added cache invalidation hook (`bump_post_list_cache`) on mutations via model signals.

- `backend/api/cache_utils.py` (new)
  - Small cache-version helper (`get_post_list_version`, `bump_post_list_cache`) for safe anonymous-response invalidation.

- `backend/api/apps.py`
  - Registers best-effort `post_save`/`post_delete`/`m2m_changed` signals for `Post`, `Comment`, `Category`, and `Post.Likes` to bump list cache version.

### Django settings / delivery (P1)
- `backend/backend/settings.py`
  - Added `django.middleware.gzip.GZipMiddleware` (HTTP compression).
  - Added local-memory cache (`LocMemCache`) and `PUBLIC_API_CACHE_TTL` (default 60s).
  - Added explicit DB config handling for Turso/libsql branch (`CONN_MAX_AGE=0`, `CONN_HEALTH_CHECKS=False` for libsql engine branch; kept `dj_database_url` parsing for non-libsql).
  - No Redis/new infrastructure added.

## 3. Before / after measurements

Environment: local workspace, real configured DB (Turso/libsql), Django test client, DEBUG query counting. Measured on 2026-12-27.

| Endpoint | Before | After (cold) | After (warm cached, anonymous) |
|---|---:|---:|---:|
| `GET /api/v1/post/lists/?page=1&page_size=50` | ~9,077–28,962 ms, 93 queries, 28,964 bytes | ~2,047 ms, 5 queries, 28,724 bytes | ~4 ms, 0 queries, 28,724 bytes |
| `GET /api/v1/post/category/list/` | ~97–149 ms, 1 query, 615 bytes | ~93–97 ms, 1 query, 615 bytes | cached path available (anonymous) |

Notes:
- The 5 remaining cold queries are: paginator COUNT, main post select, likes prefetch, batched user post counts, batched category post counts.
- Cold latency remains dominated by Turso remote round-trip latency (network/hosting constraint). Warm anonymous requests are served from process cache.

## 4. Regression checks

- `python manage.py check` (backend, venv): PASS.
- Smoke tests (Django test client, real DB):
  - `GET /api/v1/post/lists/?page=1&page_size=10` -> 200
  - `GET /api/v1/post/category/list/` -> 200
  - `GET /api/v1/post/details/<slug>/` (slug from list) -> 200, response still includes `description` and `comments`.
- Frontend lint/build were already passing earlier in this session (no frontend code changed in this optimization pass).

## 5. DB / media / migration notes

- **Turso DB was not reset/replaced.** No destructive DB operation executed.
- A migration for AI image-model removal exists: `backend/ai/migrations/0003_remove_ai_image_models.py` (generated earlier). It is **not applied**. Applying it will drop `AIImageJob`/`AIGeneratedImage` tables/data (image-generation records only; no user-upload post/profile image columns).
- Media optimization (thumbnails/WebP derivatives) was **not fully implemented** in this pass to avoid risky media-path regressions without a dedicated media pipeline/test fixture. Existing image URLs/fields were preserved; no media files deleted.
- No frontend public/assets files changed. `default-image.png` behavior not modified.

## 6. Remaining limitations / recommendations

- **Cold latency on Turso/libsql**: still network-bound (~2s for 5 remote queries in this environment). To reach <500ms cold consistently, options (all require product/infra decision): edge/closer DB region, server-side read replica/local SQLite for reads, or more aggressive denormalized/materialized counters.
- Add DB indexes only after confirming Turso query planner/execution evidence in the target environment (current schema already includes common FKs; add only if justified).
- Implement a safe media-thumbnail pipeline (management command + stored derivative field/path convention) and serve resized WebP derivatives for cards/avatars; keep originals.
- Add lightweight request timing/logging middleware for production observability (no secrets).
- Consider short CDN/browser cache headers for media/static in production hosting config.
- Apply `0003_remove_ai_image_models` only after confirming no needed AI-image DB rows must be retained.
