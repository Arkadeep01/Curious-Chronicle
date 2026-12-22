const apiBase = (
  import.meta.env.VITE_API_URL ||
  (typeof window !== "undefined" && window.location?.origin) ||
  ""
).replace(/\/$/, "");

const clientBase = (
  import.meta.env.VITE_CLIENT_URL ||
  (typeof window !== "undefined" && window.location?.origin) ||
  ""
).replace(/\/$/, "");

export const API_BASE_URL = `${apiBase}/api/v1/`;
export const SERVER_URL = apiBase;
export const CLIENT_URL = clientBase;
export const CURRENCY_SIGN = "₹";
