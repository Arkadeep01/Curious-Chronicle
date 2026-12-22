import apiInstance, { API_BASE } from "../utils/axios";

export const TITLE_GENERATION_ENDPOINT = `${API_BASE}/api/ai/generate/title/`;
export const PHRASE_GENERATION_ENDPOINT = `${API_BASE}/api/ai/generate/phrase/`;
export const WRITING_ENDPOINTS = {
  phrase: PHRASE_GENERATION_ENDPOINT,
  rewrite: `${API_BASE}/api/ai/writing/rewrite/`,
  continue: `${API_BASE}/api/ai/writing/continue/`,
  expand: `${API_BASE}/api/ai/writing/expand/`,
  shorten: `${API_BASE}/api/ai/writing/shorten/`,
  grammar: `${API_BASE}/api/ai/writing/grammar/`,
  tone: `${API_BASE}/api/ai/writing/tone/`,
};

export const IMAGE_GENERATION_ENDPOINT = `${API_BASE}/api/ai/generate/image/`;
export const imageJobEndpoint = (jobId) => `${API_BASE}/api/ai/jobs/${jobId}/`;
export const imageAcceptEndpoint = (imageId) => `${API_BASE}/api/ai/images/${imageId}/accept/`;
export const imageDeleteEndpoint = (imageId) => `${API_BASE}/api/ai/images/${imageId}/`;

export class AIRequestError extends Error {
  constructor(
    message,
    {
      code = "request_failed",
      status = null,
      details = null,
      fieldErrors = null,
      retryable = false,
    } = {},
  ) {
    super(message);
    this.name = "AIRequestError";
    this.code = code;
    this.status = status;
    this.details = details;
    this.fieldErrors = fieldErrors;
    this.retryable = retryable;
  }
}

const isPlainObject = (value) =>
  value !== null && typeof value === "object" && !Array.isArray(value);

const extractFieldErrors = (data) => {
  if (!isPlainObject(data)) return null;
  const fieldErrors = {};
  Object.entries(data).forEach(([field, value]) => {
    if (field === "error" || field === "detail") return;
    if (Array.isArray(value)) {
      fieldErrors[field] = value.map(String);
    } else if (typeof value === "string") {
      fieldErrors[field] = [value];
    } else if (isPlainObject(value)) {
      fieldErrors[field] = Object.values(value).flat().map(String);
    }
  });
  return Object.keys(fieldErrors).length > 0 ? fieldErrors : null;
};

const firstFieldMessage = (fieldErrors) => {
  if (!fieldErrors) return "";
  const [messages] = Object.values(fieldErrors);
  return messages?.[0] || "";
};

const messageForStatus = (status) => {
  if (status === 400) return "Please check the title details and try again.";
  if (status === 401) return "Your session has expired. Please log in again.";
  if (status === 403) return "You do not have permission to generate AI titles.";
  if (status === 429)
    return "Too many AI requests. Please wait a moment and try again.";
  if (status === 503)
    return "AI title generation is currently unavailable. Please try again later.";
  if (status === 504)
    return "The AI provider took too long to respond. Please try again.";
  if (status === 502)
    return "The AI provider returned an unusable response. Please try again.";
  if (status >= 500)
    return "The AI service encountered an error. Please try again.";
  return "The title suggestions could not be generated. Please try again.";
};

const parseErrorResponse = (error) => {
  const status = error.response.status;
  const data = error.response.data;
  const backendError = isPlainObject(data?.error) ? data.error : null;
  const fieldErrors = extractFieldErrors(data);
  const detail = typeof data?.detail === "string" ? data.detail : "";
  const code = backendError?.code || (status === 429 ? "rate_limited" : "request_failed");
  const details = isPlainObject(backendError?.details)
    ? backendError.details
    : null;

  let message =
    (typeof backendError?.message === "string" && backendError.message) ||
    firstFieldMessage(fieldErrors) ||
    detail ||
    messageForStatus(status);

  if (code === "quota_exceeded") {
    const limit = details?.limit;
    message =
      typeof limit === "number"
        ? `You have reached your daily AI title limit of ${limit}. Try again tomorrow.`
        : "You have reached your daily AI title limit. Try again tomorrow.";
  } else if (code === "rate_limited" && status === 429) {
    message =
      "Too many AI requests. Please wait a moment and try again.";
  } else if (code === "provider_rate_limited") {
    message =
      "The AI provider is busy right now. Please wait a moment and try again.";
  } else if (status === 401) {
    message = "Your session has expired. Please log in again.";
  } else if (
    detail &&
    status === 429 &&
    !backendError
  ) {
    message =
      "Too many AI requests. Please wait a moment and try again.";
  }

  const retryable =
    status === 408 ||
    status === 502 ||
    status === 504 ||
    status >= 500 ||
    code === "provider_rate_limited" ||
    code === "rate_limited";

  return new AIRequestError(message, {
    code,
    status,
    details,
    fieldErrors,
    retryable: retryable && code !== "quota_exceeded" && code !== "ai_disabled",
  });
};

export const normalizeAIRequestError = (error) => {
  if (error instanceof AIRequestError) return error;
  if (error?.response) return parseErrorResponse(error);

  const code = error?.code || "";
  const name = error?.name || "";
  if (code === "ECONNABORTED" || code === "ETIMEDOUT" || name === "TimeoutError") {
    return new AIRequestError(
      "The AI request timed out. Please try again.",
      { code: "client_timeout", retryable: true },
    );
  }
  if (error?.isAxiosError || error?.request) {
    return new AIRequestError(
      "Unable to reach the AI service. Check your connection and try again.",
      { code: "network_error", retryable: true },
    );
  }
  if (typeof error?.message === "string" && error.message.trim()) {
    return new AIRequestError(error.message, {
      code: "request_failed",
      retryable: true,
    });
  }
  return new AIRequestError(
    "The title suggestions could not be generated. Please try again.",
    { code: "request_failed", retryable: true },
  );
};

const postAI = async (endpoint, payload, { signal } = {}) => {
  try {
    const response = await apiInstance.post(endpoint, payload, { signal });
    return response.data;
  } catch (error) {
    if (
      signal?.aborted ||
      error?.code === "ERR_CANCELED" ||
      error?.name === "CanceledError" ||
      error?.name === "AbortError"
    ) {
      throw error;
    }
    throw normalizeAIRequestError(error);
  }
};

export const generateTitles = async (payload, options = {}) =>
  postAI(TITLE_GENERATION_ENDPOINT, payload, options);

export const generateWriting = async (action, payload, options = {}) => {
  const endpoint = WRITING_ENDPOINTS[action];
  if (!endpoint) {
    throw new AIRequestError(`Unsupported AI writing action: ${action}`, { code: "invalid_action" });
  }
  return postAI(endpoint, { ...payload, action }, options);
};

export const generateImageJob = async (payload, options = {}) =>
  postAI(IMAGE_GENERATION_ENDPOINT, payload, options);

export const getImageJob = async (jobId, { signal } = {}) => {
  try {
    const response = await apiInstance.get(imageJobEndpoint(jobId), { signal });
    return response.data;
  } catch (error) {
    if (signal?.aborted || error?.code === "ERR_CANCELED" || error?.name === "CanceledError" || error?.name === "AbortError") throw error;
    throw normalizeAIRequestError(error);
  }
};

export const acceptGeneratedImage = async (imageId, options = {}) =>
  postAI(imageAcceptEndpoint(imageId), {}, options);

export const deleteGeneratedImage = async (imageId, { signal } = {}) => {
  try {
    const response = await apiInstance.delete(imageDeleteEndpoint(imageId), { signal });
    return response.data;
  } catch (error) {
    if (signal?.aborted || error?.code === "ERR_CANCELED" || error?.name === "CanceledError" || error?.name === "AbortError") throw error;
    throw normalizeAIRequestError(error);
  }
};

export default {
  generateTitles,
  generateWriting,
  generateImageJob,
  getImageJob,
  acceptGeneratedImage,
  deleteGeneratedImage,
  normalizeAIRequestError,
  WRITING_ENDPOINTS,
};
