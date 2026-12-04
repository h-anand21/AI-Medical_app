/**
 * HTTP client for the AI Medical FastAPI backend.
 * Keeps error shapes explicit so UI states distinguish network errors,
 * file validation rejections, and unconfigured Vision AI providers.
 */

const LOCAL_API_BASE = "http://127.0.0.1:8000";
const PROD_RENDER_API_BASE = "https://ai-medical-app-7kqn.onrender.com";
const SESSION_KEY_STORAGE = "ai-medical-custom-gemini-key";

export const DEFAULT_VISION_PROVIDER = "auto";

export const VISION_PROVIDERS = [
  {
    id: "auto",
    code: "01",
    name: "Auto (Gemini → Cloud Vision)",
    shortLabel: "Auto Fallback",
    badge: "Recommended",
    description:
      "Uses Google Gemini Vision first and automatically shifts to Cloud Vision API if Gemini hits quota or server busy limits.",
  },
  {
    id: "gemini",
    code: "02",
    name: "Google Gemini Vision",
    shortLabel: "Gemini Vision",
    badge: "Full Multimodal AI",
    description:
      "Reads lab reports, prescriptions, and diagrams with Hindi/Bengali translation and grounded Document Chatbot.",
  },
  {
    id: "cloud_vision",
    code: "03",
    name: "Google Cloud Vision API",
    shortLabel: "Cloud Vision OCR",
    badge: "OCR + BBox",
    description:
      "Extracts printed/handwritten text lines, pixel bounding boxes, and Python lab range checks via vision.googleapis.com.",
  },
  {
    id: "ollama",
    code: "04",
    name: "Local Ollama (Qwen3-VL)",
    shortLabel: "Offline Ollama",
    badge: "Local Privacy",
    description:
      "Runs 100% offline on your own machine or Colab GPU tunnel without sending documents to cloud APIs.",
  },
];

export function getApiBaseUrl() {
  const configured = import.meta.env?.VITE_API_URL;
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host && host !== "localhost" && host !== "127.0.0.1") {
      return PROD_RENDER_API_BASE;
    }
  }
  return LOCAL_API_BASE;
}

export function getStoredCustomGeminiKey() {
  try {
    return window.sessionStorage.getItem(SESSION_KEY_STORAGE) || "";
  } catch {
    return "";
  }
}

export function saveCustomGeminiKey(rawKey) {
  try {
    const cleaned = (rawKey || "").trim();
    if (cleaned) {
      window.sessionStorage.setItem(SESSION_KEY_STORAGE, cleaned);
    } else {
      window.sessionStorage.removeItem(SESSION_KEY_STORAGE);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

export class ApiError extends Error {
  constructor({ status = 0, code = "api_error", message = "Request failed.", validatedDocument = null }) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.validatedDocument = validatedDocument;
  }
}

function buildHeaders(authToken, extra = {}) {
  const headers = { ...extra };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  const backupKey = getStoredCustomGeminiKey();
  if (backupKey) {
    headers["X-Gemini-Api-Key"] = backupKey;
  }
  return headers;
}

function parseErrorPayload(status, payload, fallbackMessage) {
  const detail = payload?.detail ?? payload;
  if (detail && typeof detail === "object") {
    return new ApiError({
      status,
      code: detail.error || (status === 429 ? "rate_limited" : "api_error"),
      message: detail.message || fallbackMessage,
      validatedDocument: detail.validated_document || null,
    });
  }
  return new ApiError({
    status,
    code:
      status === 503
        ? "vision_provider_not_configured"
        : status === 429
          ? "rate_limited"
          : status >= 400 && status < 500
            ? "validation_error"
            : "api_error",
    message: typeof detail === "string" ? detail : fallbackMessage,
  });
}

async function requestJson(path, { method = "GET", body, authToken, timeoutMs = 15000, signal } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  if (signal) {
    signal.addEventListener("abort", () => controller.abort(), { once: true });
  }

  try {
    const res = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      headers: buildHeaders(authToken, body ? { "Content-Type": "application/json" } : {}),
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    const text = await res.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { detail: text };
      }
    }

    if (!res.ok) {
      throw parseErrorPayload(res.status, data, `Backend responded with HTTP ${res.status}.`);
    }
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err?.name === "AbortError") {
      throw new ApiError({
        status: 408,
        code: "timeout",
        message: "Request timed out while waiting for the FastAPI backend.",
      });
    }
    throw new ApiError({
      status: 0,
      code: "network_error",
      message:
        "Cannot reach the FastAPI backend at " +
        getApiBaseUrl() +
        ". Start uvicorn on port 8000 or check VITE_API_URL.",
    });
  } finally {
    clearTimeout(timer);
  }
}

function uploadMultipartWithProgress(path, formData, { onProgress, authToken, timeoutMs = 90000 } = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${getApiBaseUrl()}${path}`, true);
    xhr.timeout = timeoutMs;
    if (authToken) {
      xhr.setRequestHeader("Authorization", `Bearer ${authToken}`);
    }
    const backupKey = getStoredCustomGeminiKey();
    if (backupKey) {
      xhr.setRequestHeader("X-Gemini-Api-Key", backupKey);
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && typeof onProgress === "function") {
        const pct = Math.min(100, Math.round((evt.loaded / evt.total) * 100));
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      let data;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = { detail: xhr.responseText };
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        if (typeof onProgress === "function") onProgress(100);
        resolve(data);
      } else {
        reject(
          parseErrorPayload(
            xhr.status,
            data,
            `Backend responded with HTTP ${xhr.status}.`
          )
        );
      }
    };

    xhr.onerror = () => {
      reject(
        new ApiError({
          status: 0,
          code: "network_error",
          message:
            "Could not connect to FastAPI backend at " +
            getApiBaseUrl() +
            ". Make sure the backend server is running.",
        })
      );
    };

    xhr.ontimeout = () => {
      reject(
        new ApiError({
          status: 408,
          code: "timeout",
          message: "Analysis timed out. Try a smaller file or clearer image.",
        })
      );
    };

    xhr.send(formData);
  });
}

export function fetchHealth(options = {}) {
  return requestJson("/health", { ...options, timeoutMs: 5000 });
}

export function inspectDocumentUpload(file, options = {}) {
  const formData = new FormData();
  formData.append("file", file);
  return uploadMultipartWithProgress("/api/documents/upload", formData, options);
}

export function analyzeDocument({
  file,
  documentType,
  language,
  visionProvider,
  onProgress,
  authToken,
}) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_type", documentType || "Medical Report");
  formData.append("language", language || "en");
  if (visionProvider) {
    formData.append("vision_provider", visionProvider);
  }
  return uploadMultipartWithProgress("/api/analyze/auto", formData, {
    onProgress,
    authToken,
  });
}

export function translateUiLabels(targetLanguage, visionProvider, authToken) {
  return requestJson("/api/translate/ui", {
    method: "POST",
    body: {
      target_language: targetLanguage,
      vision_provider: visionProvider || null,
    },
    authToken,
    timeoutMs: 45000,
  });
}

export function translateAnalysis(analysis, targetLanguage, visionProvider, authToken) {
  return requestJson("/api/translate", {
    method: "POST",
    body: {
      analysis,
      target_language: targetLanguage,
      vision_provider: visionProvider || null,
    },
    authToken,
    timeoutMs: 45000,
  });
}

export function askDocumentChat({
  analysisId,
  analysisContext,
  question,
  language = "en",
  visionProvider,
  authToken,
}) {
  return requestJson("/api/chat", {
    method: "POST",
    body: {
      analysis_id: analysisId || analysisContext?.analysis_id || null,
      analysis_context: analysisContext,
      question,
      language,
      vision_provider: visionProvider || null,
    },
    authToken,
    timeoutMs: 45000,
  });
}

export function fetchHistory(authToken) {
  return requestJson("/api/history", { authToken });
}

export function fetchResultById(analysisId, authToken) {
  return requestJson(`/api/results/${encodeURIComponent(analysisId)}`, { authToken });
}

export function deleteDocumentRecord(analysisId, authToken) {
  return requestJson(`/api/documents/${encodeURIComponent(analysisId)}`, {
    method: "DELETE",
    authToken,
  });
}
