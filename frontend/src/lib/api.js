/**
 * src/lib/api.js - Centralized API client for TaxSaathi.
 *
 * Auth:
 * - Access JWT lives in memory (15 minutes). Sent as Authorization: Bearer.
 * - Refresh token is an httpOnly cookie set by the backend (7 days). JS cannot read it.
 * - Requests use credentials: "include" so the refresh cookie is sent to /auth/*.
 * - taxsaathi_session is a first-party flag cookie matching refresh TTL for route guards.
 * - User and firm are first-party cookies (display only).
 * - Silent refresh: before expiry, and once on 401.
 * - Reads VITE_API_URL, default http://139.84.218.33
 */

const API_BASE = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || 'http://139.84.218.33';
const SESSION_KEY = 'taxsaathi_session';
const USER_KEY = 'taxsaathi_user';
const FIRM_KEY = 'taxsaathi_firm';
const LEGACY_TOKEN_KEY = 'taxsaathi_token';
const ACCESS_TTL_SECONDS = 15 * 60;
const REFRESH_TTL_SECONDS = 7 * 24 * 60 * 60;
const REFRESH_SKEW_MS = 60 * 1000;
const PUBLIC_PATHS = new Set(['/auth/login', '/auth/register', '/auth/logout', '/auth/refresh', '/health']);

let accessToken = null;
let accessTokenExp = 0;
let refreshInFlight = null;
let logoutInFlight = false;

// ── Cookie helpers ────────────────────────────────────────────────────────────

function cookieSecureSuffix() {
  return window.location.protocol === 'https:' ? '; Secure' : '';
}

function writeCookie(name, value, maxAgeSeconds) {
  const ttl = Math.max(0, Math.floor(maxAgeSeconds));
  document.cookie = `${name}=${encodeURIComponent(value)}; Path=/; Max-Age=${ttl}; SameSite=Lax${cookieSecureSuffix()}`;
}

function readCookie(name) {
  const prefix = `${name}=`;
  const parts = document.cookie.split(';');
  for (let i = 0; i < parts.length; i += 1) {
    const part = parts[i].trim();
    if (part.startsWith(prefix)) {
      return decodeURIComponent(part.slice(prefix.length));
    }
  }
  return null;
}

function eraseCookie(name) {
  document.cookie = `${name}=; Path=/; Max-Age=0; SameSite=Lax${cookieSecureSuffix()}`;
}

function sessionMaxAge() {
  const expRaw = readCookie(SESSION_KEY);
  if (!expRaw) return REFRESH_TTL_SECONDS;
  const ttl = Number(expRaw) - Math.floor(Date.now() / 1000);
  return ttl > 0 ? ttl : 0;
}

function jwtExpiryUnix(token) {
  try {
    const base64 = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
    const payload = JSON.parse(atob(padded));
    if (typeof payload.exp === 'number') return payload.exp;
  } catch {
    // fall through
  }
  return Math.floor(Date.now() / 1000) + ACCESS_TTL_SECONDS;
}

function purgeLegacyLocalStorage() {
  try {
    localStorage.removeItem(LEGACY_TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    localStorage.removeItem(FIRM_KEY);
  } catch {
    // private mode / disabled storage
  }
}

purgeLegacyLocalStorage();

function rememberSession(refreshExpiresIn) {
  const ttl = Number(refreshExpiresIn) > 0 ? Number(refreshExpiresIn) : REFRESH_TTL_SECONDS;
  const exp = Math.floor(Date.now() / 1000) + ttl;
  writeCookie(SESSION_KEY, String(exp), ttl);
}

function clearClientAuth() {
  accessToken = null;
  accessTokenExp = 0;
  eraseCookie(SESSION_KEY);
  eraseCookie(USER_KEY);
  eraseCookie(FIRM_KEY);
  eraseCookie(LEGACY_TOKEN_KEY);
  purgeLegacyLocalStorage();
}

function postLogout() {
  if (logoutInFlight) return;
  logoutInFlight = true;
  fetch(`${API_BASE}/auth/logout`, {
    method: 'POST',
    credentials: 'include',
  })
    .catch(() => {})
    .finally(() => {
      logoutInFlight = false;
    });
}

// ── Token & session storage helpers ──────────────────────────────────────────

export function getToken() {
  return accessToken;
}

export function setToken(token, meta = {}) {
  if (!token) return;
  accessToken = token;
  accessTokenExp = jwtExpiryUnix(token) * 1000;
  rememberSession(meta.refresh_expires_in);
}

export function clearToken() {
  clearClientAuth();
  postLogout();
}

export function getUser() {
  try {
    const raw = readCookie(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setUser(user) {
  if (user) {
    writeCookie(USER_KEY, JSON.stringify(user), sessionMaxAge() || REFRESH_TTL_SECONDS);
  }
}

export function getFirm() {
  try {
    const raw = readCookie(FIRM_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setFirm(firm) {
  if (firm) {
    writeCookie(FIRM_KEY, JSON.stringify(firm), sessionMaxAge() || REFRESH_TTL_SECONDS);
  }
}

export function isAuthenticated() {
  if (accessToken && accessTokenExp > Date.now()) return true;
  const expRaw = readCookie(SESSION_KEY);
  if (!expRaw) return false;
  const exp = Number(expRaw);
  return Number.isFinite(exp) && exp * 1000 > Date.now();
}

function applySessionPayload(data) {
  if (!data || !data.access_token) return null;
  setToken(data.access_token, { refresh_expires_in: data.refresh_expires_in });
  if (data.user) setUser(data.user);
  if (data.firm) setFirm(data.firm);
  return data.access_token;
}

async function refreshAccessToken() {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const response = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
    });
    if (!response.ok) {
      throw new Error('refresh_failed');
    }
    const data = await response.json();
    const token = applySessionPayload(data);
    if (!token) throw new Error('refresh_failed');
    return token;
  })().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

export async function ensureAccessToken() {
  if (accessToken && accessTokenExp - Date.now() > REFRESH_SKEW_MS) {
    return accessToken;
  }
  if (accessToken && accessTokenExp > Date.now()) {
    try {
      return await refreshAccessToken();
    } catch {
      return accessToken;
    }
  }
  if (!isAuthenticated()) {
    return null;
  }
  try {
    return await refreshAccessToken();
  } catch {
    clearClientAuth();
    return null;
  }
}

// ── HTTP Core Wrapper ─────────────────────────────────────────────────────────

function jsonHeaders(isFormData = false, token = accessToken) {
  const headers = {};
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!isFormData) {
    headers['Content-Type'] = 'application/json';
  }
  return headers;
}

function handleUnauthorized() {
  clearToken();
  if (window.location.pathname !== '/login') {
    window.location.href = '/login?reason=session_expired';
  }
}

async function parseError(response) {
  let detail = `Request failed (${response.status})`;
  try {
    const err = await response.json();
    detail = err.detail || err.message || detail;
  } catch {
    // ignore JSON parse failure
  }
  return detail;
}

async function rawFetch(method, path, body, isFormData, token) {
  const url = `${API_BASE}${path}`;
  const options = {
    method,
    credentials: 'include',
    headers: jsonHeaders(isFormData, token),
  };
  if (body !== null) {
    options.body = isFormData ? body : JSON.stringify(body);
  }
  try {
    return await fetch(url, options);
  } catch {
    throw new Error(`Cannot reach backend at ${API_BASE}. Is the backend running?`);
  }
}

async function request(method, path, body = null, isFormData = false) {
  const publicPath = PUBLIC_PATHS.has(path);
  if (!publicPath) {
    const token = await ensureAccessToken();
    if (!token) {
      handleUnauthorized();
      throw new Error('Session expired, please sign in again.');
    }
  }

  let response = await rawFetch(method, path, body, isFormData, accessToken);

  if (response.status === 401 && !publicPath) {
    try {
      const token = await refreshAccessToken();
      response = await rawFetch(method, path, body, isFormData, token);
    } catch {
      handleUnauthorized();
      throw new Error('Session expired, please sign in again.');
    }
    if (response.status === 401) {
      handleUnauthorized();
      throw new Error('Session expired, please sign in again.');
    }
  }

  if (!response.ok) {
    throw new Error(await parseError(response));
  }

  if (response.status === 204) return null;
  return response.json();
}

// ── API Surface ───────────────────────────────────────────────────────────────

export const api = {
  // Auth
  auth: {
    register: async (name, email, password, firmName) => {
      const data = await request('POST', '/auth/register', { name, email, password, firm_name: firmName });
      applySessionPayload(data);
      return data;
    },

    login: async (email, password) => {
      const data = await request('POST', '/auth/login', { email, password });
      applySessionPayload(data);
      return data;
    },

    logout: async () => {
      clearClientAuth();
      try {
        await request('POST', '/auth/logout');
      } catch {
        // cookie already cleared client-side
      }
    },

    refresh: () => refreshAccessToken(),

    me: () => request('GET', '/auth/me'),
  },

  // Health
  health: () => request('GET', '/health'),

  // Dashboard
  dashboard: {
    summary: () => request('GET', '/dashboard/summary'),
    roiSummary: () => request('GET', '/api/roi/summary'),
  },

  deadlines: {
    list: (days = 30) => request('GET', `/api/deadlines?days=${encodeURIComponent(days)}`),
  },

  // Clients
  clients: {
    list: () => request('GET', '/clients'),
    create: (data) => request('POST', '/clients', data),
  },

  // Cases
  cases: {
    list: () => request('GET', '/cases'),
    get: (id) => request('GET', `/cases/${id}`),
    create: (data) => request('POST', '/cases', data),
    deleteAll: () => request('DELETE', '/cases'),
  },

  // Activities
  activities: {
    list: () => request('GET', '/activities'),
  },

  // Documents
  documents: {
    upload: (caseId, file) => {
      const fd = new FormData();
      fd.append('file', file);
      return request('POST', `/cases/${caseId}/documents`, fd, true);
    },
    list: (caseId) => request('GET', `/cases/${caseId}/documents`),
    file: async (caseId, docId) => {
      await ensureAccessToken();
      let response = await fetch(`${API_BASE}/cases/${caseId}/documents/${docId}/file`, {
        credentials: 'include',
        headers: jsonHeaders(true, accessToken),
      });
      if (response.status === 401) {
        try {
          const token = await refreshAccessToken();
          response = await fetch(`${API_BASE}/cases/${caseId}/documents/${docId}/file`, {
            credentials: 'include',
            headers: jsonHeaders(true, token),
          });
        } catch {
          handleUnauthorized();
          throw new Error('Session expired, please sign in again.');
        }
      }
      if (response.status === 401) {
        handleUnauthorized();
        throw new Error('Session expired, please sign in again.');
      }
      if (!response.ok) {
        throw new Error('Source file is not available.');
      }
      const blob = await response.blob();
      return URL.createObjectURL(blob);
    },
    update: (caseId, docId, extractedJson) =>
      request('PUT', `/cases/${caseId}/documents/${docId}`, { extracted_json: extractedJson }),
  },

  // Reconciliation
  reconciliation: {
    run: (invoiceFile, paymentFile, dateToleranceDays = 3, amountTolerance = 1.0) => {
      const fd = new FormData();
      fd.append('invoice_file', invoiceFile);
      fd.append('payment_file', paymentFile);
      fd.append('date_tolerance_days', String(dateToleranceDays));
      fd.append('amount_tolerance', String(amountTolerance));
      return request('POST', '/reconciliation/run', fd, true);
    },
    reconcileCase: (caseId, paymentFile, invoiceFile = null, dateToleranceDays = 3, amountTolerance = 1.0) => {
      const fd = new FormData();
      fd.append('payment_file', paymentFile);
      if (invoiceFile) {
        fd.append('invoice_file', invoiceFile);
      }
      fd.append('date_tolerance_days', String(dateToleranceDays));
      fd.append('amount_tolerance', String(amountTolerance));
      return request('POST', `/cases/${caseId}/reconcile`, fd, true);
    },
    getCaseReconciliation: (caseId) => request('GET', `/cases/${caseId}/reconcile`),
  },

  itc: {
    match: (booksFile, gstr2bFile) => {
      const data = new FormData();
      data.append('books_file', booksFile);
      data.append('gstr2b_file', gstr2bFile);
      return request('POST', '/api/itc/match', data, true);
    },
  },

  askData: {
    ask: (question) => request('POST', '/api/ask-data', { question }),
  },

  // Advisory RAG
  advisory: {
    ask: (question, caseId = null, topK = 7) =>
      request('POST', '/advisory/ask', { query: question, case_id: caseId, top_k: topK }),
    history: (caseId = null) =>
      request('GET', caseId ? `/advisory/history?case_id=${caseId}` : '/advisory/history'),
    health: () => request('GET', '/api/advisory/health'),
  },

  notice: {
    draft: (file) => {
      const form = new FormData();
      form.append('file', file);
      return request('POST', '/api/notice/draft', form, true);
    },
  },

  // Client communication drafts
  drafts: {
    create: (caseId) => request('POST', '/draft', { case_id: caseId }),
    sendEmail: (toEmail, subject, body) =>
      request('POST', '/api/communication/send-email', {
        to_email: toEmail,
        subject,
        body,
      }),
  },

  // Review & Approve
  review: {
    list: () => request('GET', '/review/items'),
    takeAction: (itemId, action) => request('POST', `/review/items/${itemId}/action`, { action }),
  },

  voice: {
    turn: (caseId, wavBlob, rowKey = '') => {
      const fd = new FormData();
      fd.append('case_id', caseId);
      fd.append('row_key_value', rowKey);
      fd.append('audio', wavBlob, 'speech.wav');
      return request('POST', '/voice/turn', fd, true);
    },
    remind: (caseId, language = 'hi-IN') =>
      request('POST', '/voice/remind', { case_id: caseId, language }),
    transcribe: (wavBlob) => {
      const fd = new FormData();
      fd.append('audio', wavBlob, 'speech.wav');
      return request('POST', '/voice/transcribe', fd, true);
    },
  },
};
