/**
 * Resolve media paths to the correct origin.
 * - Supabase/absolute external URLs are preserved.
 * - Backend media paths are resolved against the configured API base.
 * - Frontend static assets remain on the frontend origin.
 */
const resolveApiBase = () => {
  const envBase = import.meta.env.VITE_API_URL;
  if (typeof envBase === "string" && envBase.trim()) {
    return envBase.replace(/\/$/, "");
  }
  if (typeof window !== "undefined" && window.location?.origin) {
    return window.location.origin.replace(/\/$/, "");
  }
  return "";
};

const isFrontendStaticAsset = (path) =>
  path.startsWith("/images/") ||
  path.startsWith("/About/") ||
  path === "/logo.png" ||
  path.startsWith("/favicon");

export const DEFAULT_AVATAR = "/images/default.png";
export const DEFAULT_POST_IMAGE = "/images/default.png";

export function getMediaUrl(url) {
  if (url === null || url === undefined) return "";
  if (typeof url !== "string") return "";
  const trimmed = url.trim();
  if (!trimmed) return "";

  if (trimmed.startsWith("data:") || trimmed.startsWith("blob:")) {
    return trimmed;
  }

  const apiBase = resolveApiBase();

  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    try {
      const parsed = new URL(trimmed);
      // Rebase backend-hosted media/default paths to the configured API base.
      if (parsed.pathname.startsWith("/media/") || parsed.pathname.startsWith("/default/")) {
        return apiBase ? `${apiBase}${parsed.pathname}${parsed.search}${parsed.hash}` : `${parsed.pathname}${parsed.search}${parsed.hash}`;
      }
    } catch {
      return "";
    }
    return trimmed;
  }

  const path = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  if (isFrontendStaticAsset(path)) return path;
  return apiBase ? `${apiBase}${path}` : path;
}

export function withImageFallback(event, fallback = DEFAULT_POST_IMAGE) {
  const img = event?.currentTarget;
  if (!img || img.dataset.fallbackApplied === "true") return;
  img.dataset.fallbackApplied = "true";
  img.src = fallback;
}
