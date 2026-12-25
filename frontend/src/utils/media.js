/**
 * Resolve API media paths to full URLs on the backend host.
 * Database-driven media is always served by the backend (MEDIA_URL/SITE_URL).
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

export function getMediaUrl(url) {
  if (!url || typeof url !== "string") return "";

  const apiBase = resolveApiBase();

  if (
    url.startsWith("http://") ||
    url.startsWith("https://") ||
    url.startsWith("data:") ||
    url.startsWith("blob:")
  ) {
    try {
      const parsed = new URL(url);
      if (parsed.pathname.startsWith("/media/")) {
        return `${apiBase}${parsed.pathname}`;
      }
    } catch {
      return "";
    }
    return url;
  }

  const path = url.startsWith("/") ? url : `/${url}`;
  return `${apiBase}${path}`;
}
