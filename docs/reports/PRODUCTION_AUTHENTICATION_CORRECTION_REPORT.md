# Production Authentication Correction Report

Date: 2026-12-27  
Project: `D:\CuriousChronicle`  
Scope: Frontend-backend authentication integration audit/correction (no UI redesign, no Turso/Supabase/AI feature changes)

## Live targets

- Frontend: https://curious-chronicle.vercel.app
- Backend: https://curious-chronicle-blogging.onrender.com

## 1. Root Cause Audit

### Observed symptom (reported)

- Deployed frontend received HTTP 400 responses from:
  - `POST /api/v1/user/token/refresh/`
  - `POST /api/v1/user/register/`

### Actual backend contract (source + local contract tests)

Backend routes (`backend/api/urls.py`):

- `POST /api/v1/user/token/` -> `MyTokenObtainPairView` (login, sets HttpOnly refresh cookie, returns access token)
- `POST /api/v1/user/token/refresh/` -> `CookieTokenRefreshView` (reads refresh token from HttpOnly cookie only)
- `POST /api/v1/user/register/` -> `RegisterView` (`RegisterSerializer`)
- `POST /api/v1/user/logout/` -> `LogoutView`

`CookieTokenRefreshView` (source) behavior:

- Missing refresh cookie: **401** `{"detail":"Refresh token cookie missing."}`
- Invalid/expired/blacklisted refresh token: **401** `{"detail":"Token is invalid or expired."}` + clears refresh cookie
- Untrusted origin: **403**
- Valid cookie: **200** `{"access":"..."}` and rotates/sets refresh cookie

`RegisterSerializer` required fields (source): `full_name`, `email`, `password`, `password2`.

Local isolated contract tests (Django test client, local sqlite DB; no production records touched) confirmed:

- refresh no cookie => `401 {"detail":"Refresh token cookie missing."}`
- register invalid => `400` with field errors (e.g. `full_name`, `email`)
- register valid => `201` (`full_name`, `email`)
- duplicate email => `400 {"email":["A user with this email already exists."]}`
- login success => `200` with `access` + refresh cookie set
- login bad password => `401`
- refresh valid cookie + trusted origin => `200` with `access`
- refresh bad cookie => `401` invalid/expired
- logout => `200` and refresh cookie cleared

### Root causes identified

1. **Anonymous session initialization triggered refresh requests with no refresh token.**
   - `frontend/src/layouts/MainWrapper.jsx` always called `restoreUserSession()` on app load.
   - `frontend/src/utils/auth.js` `setUser()` always POSTed `/api/v1/user/token/refresh/` even when there was no session.
   - Refresh token is HttpOnly (not readable by JS), so there was no client-side session-hint guard.
   - Result: every anonymous visitor produced a refresh request that fails (401 in current backend; 400 possible on older deployed backend behavior). This matches the reported refresh 400 symptom.

2. **Session restore / interceptor cleared sessions on temporary backend outages.**
   - `setUser()` cleared local auth state on any non-401/400 error path (including network failure).
   - Axios response interceptor cleared session on any refresh failure (including network/5xx).
   - Result: temporary backend outage could wipe a valid session on reload.

3. **Registration UX did not surface backend field validation clearly and had flow mismatch.**
   - Frontend showed backend errors only as toast and reset the form on failure.
   - Frontend pre-validation was stricter/misaligned in places (e.g. minimum length message vs Django validators) and did not display field-level backend errors beside inputs.
   - Register flow auto-logged in in `auth.js` but `Register.jsx` redirected to `/login/` after success (confusing flow).
   - Backend 400s for registration are expected for invalid/duplicate input; the frontend needed to render those field errors.

4. **Live backend availability during verification was unstable.**
   - During this correction pass, live backend requests to Render returned connection-closed/unreachable responses (likely cold start/redeploy window after prior migration fix push). Live end-to-end verification could not be fully completed in this run (see Remaining Blockers).

## 2. Changes Applied

### Frontend

- `frontend/src/utils/auth.js`
  - Added non-sensitive local session hint (`cc_has_session`) to indicate that a refresh-cookie session exists (no token stored).
  - Prevented refresh call on anonymous startup when no session hint exists.
  - Preserved session hint on temporary backend/network/5xx restore failures (do not force logout on outage).
  - Cleared session/hint on invalid/expired/missing/forbidden refresh responses.
  - Hardened `setAuthUser` decode handling.

- `frontend/src/utils/axios.js`
  - Refresh interceptor now clears session only for invalid refresh responses (400/401/403).
  - For network/5xx refresh failures, keeps session hint and clears only in-memory access token (prevents outage-forced logout / refresh recursion issues).

- `frontend/src/views/auth/Register.jsx`
  - Displays backend validation errors beside relevant fields (`full_name`, `email`, `password`, `password2`, non-field/terms).
  - Keeps entered values on validation failure (clears passwords when password validation fails).
  - Enforces terms checkbox client-side.
  - Uses navigation flow consistent with auto-login (no forced `/login/` redirect after successful register/login).

- `frontend/src/views/auth/Login.jsx`
  - Keeps email on failed login; clears password only.
  - Normalizes error message display.

- `frontend/src/index.css`
  - Added minimal `.auth-field-error` styling for inline auth validation messages.

### Backend

- No backend auth logic changes required by this pass; source contract already matched the intended HttpOnly-cookie refresh design.
- Prior production-blocking migration fix was already applied/pushed (`backend/libsql_turso/*`) so Render startup is not blocked by `ai.0003`.

## 3. Request/Response Contracts (current source)

### Register

`POST /api/v1/user/register/` (JSON)

Request:

```json
{
  "full_name": "Test User",
  "email": "user@example.com",
  "password": "StrongPass!234",
  "password2": "StrongPass!234"
}
```

Success: `201` with registered user fields (per serializer).  
Validation failure: `400` with field errors, e.g.

```json
{"email":["A user with this email already exists."]}
```

### Login

`POST /api/v1/user/token/` (JSON)

Request:

```json
{"email":"user@example.com","password":"StrongPass!234"}
```

Success: `200` with access token payload; refresh token set as HttpOnly cookie (`cc_refresh_token`).  
Invalid credentials: `401`.

### Refresh

`POST /api/v1/user/token/refresh/` (JSON body can be `{}`; credentials/cookie required)

- No/invalid refresh cookie: `401`
- Valid refresh cookie: `200` `{"access":"..."}` (refresh cookie rotated/reset)
- Untrusted origin: `403`

### Logout

`POST /api/v1/user/logout/` (credentials/cookie)

- Success: `200` `{"message":"Logged out successfully"}`; refresh cookie cleared.

## 4. Tests / Verification

### Automated/local contract tests (passed)

Environment: isolated local Django test setup (local sqlite DB, no production DB writes).

Passed checks:

1. Anonymous refresh (no cookie) returns 401 with detail (no 400 crash/stack trace).
2. Invalid registration returns 400 with field-level errors.
3. Successful registration returns 201.
4. Duplicate registration returns 400 field error.
5. Successful login returns 200 + access + refresh cookie.
6. Invalid login returns 401.
7. Valid refresh with cookie + trusted origin returns 200 + access.
8. Invalid refresh token returns 401 and is handled as invalid session.
9. Logout returns 200.

### Frontend build

- `frontend`: `npm run build` passed (existing chunk-size warning only).

### Live Vercel–Render integration

- Attempted live backend probes during this pass: Render backend connection closed/unreachable (timeouts/connection aborted). Could not complete live login/refresh/register browser-flow verification against production in this run.
- Because live tests did not fully pass, task is **not marked complete**.

## 5. Security / Config Notes (verify in deployment env)

- Keep `CORS_ALLOW_CREDENTIALS=True` with explicit `CORS_ALLOWED_ORIGINS` (no wildcard).
- Ensure Render env has correct `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `ALLOWED_HOSTS`, `FRONTEND_URL`, `SITE_URL`.
- Keep refresh cookie HttpOnly; `SameSite=None` requires `Secure=True` (already enforced by settings).
- Frontend must use correct `VITE_API_URL` on Vercel (`https://curious-chronicle-blogging.onrender.com`).

## 6. Remaining Blockers

- Live Render backend was unreachable during final verification window (connection closed / likely redeploy). Re-run live auth tests after Render is healthy:
  - anonymous load (no refresh spam / no 400 loop)
  - register invalid/duplicate/success
  - login success/failure
  - refresh valid/expired/missing
  - reload session restore
  - logout cleanup
  - temporary outage behavior
- If live refresh still returns 400 after redeploy, capture deployed backend logs/response body and confirm Render is running latest source containing `CookieTokenRefreshView` cookie-based behavior.
