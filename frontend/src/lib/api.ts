// Talks to the FastAPI server. The login token is kept in localStorage under the
// same key as the earlier page, so people who were logged in stay logged in.
const TOKEN_KEY = "smartNotesToken";

export const CATEGORIES = ["Study", "Money", "Travel", "Shopping"] as const;
export type Category = (typeof CATEGORIES)[number];

export interface Note {
  id: string;
  text: string;
  category: Category;
  uncertain: boolean;
  confidence: number;
  source: string;
  created_at: string;
  corrected: boolean;
  score?: number;
}

export interface Profile {
  username: string;
  display_name: string;
  created_at: string;
  active_sessions: number;
  notes: number;
  by_category: Record<Category, number>;
  uncertain: number;
}

export interface SearchResult {
  query: string;
  approach: string;
  results: Note[];
  related: Note[];
  message: string | null;
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t: string) => localStorage.setItem(TOKEN_KEY, t);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

/** Called with the X-Served-By header of every answer (Version 4: which server answered). */
let onServedBy: (server: string) => void = () => {};
export const watchServedBy = (fn: (server: string) => void) => {
  onServedBy = fn;
};

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d: { msg: string }) => d.msg).join("; ");
  } catch {
    /* not JSON */
  }
  return `Request failed (HTTP ${res.status}).`;
}

async function request<T>(method: string, url: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(url, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  const server = res.headers.get("X-Served-By");
  if (server) onServedBy(server);
  if (!res.ok) throw new ApiError(await errorMessage(res), res.status);
  return res.json() as Promise<T>;
}

export const api = {
  register: (username: string, password: string, display_name: string) =>
    request<{ username: string }>("POST", "/api/register", { username, password, display_name }),
  login: async (username: string, password: string) => {
    const r = await request<{ token: string }>("POST", "/api/login", { username, password });
    setToken(r.token);
  },
  logout: async () => {
    try {
      await request("POST", "/api/logout");
    } finally {
      clearToken();
    }
  },
  me: () => request<Profile>("GET", "/api/me"),
  notes: (category?: string) =>
    request<Note[]>("GET", "/api/notes" + (category ? `?category=${encodeURIComponent(category)}` : "")),
  addNote: (text: string) => request<Note>("POST", "/api/notes", { text }),
  correct: (id: string, category: Category) =>
    request<Note>("PATCH", `/api/notes/${encodeURIComponent(id)}`, { category }),
  editNote: (id: string, text: string) =>
    request<Note>("PUT", `/api/notes/${encodeURIComponent(id)}`, { text }),
  deleteNote: (id: string) => request("DELETE", `/api/notes/${encodeURIComponent(id)}`),
  loadStarter: () => request<{ added: number; total: number }>("POST", "/api/notes/load-starter"),
  search: (q: string) => request<SearchResult>("GET", `/api/search?q=${encodeURIComponent(q)}`),
};

// The same rules the server checks (smart_notes/auth.py); shown as a live checklist.
export const USERNAME_RULES = [
  { label: "3 to 30 characters", test: (u: string) => u.length >= 3 && u.length <= 30 },
  { label: "only letters, numbers or _ (no spaces)", test: (u: string) => /^[A-Za-z0-9_]+$/.test(u) },
];
export const PASSWORD_RULES = [
  { label: "at least 8 characters", test: (p: string) => p.length >= 8 },
  { label: "one capital letter (A-Z)", test: (p: string) => /[A-Z]/.test(p) },
  { label: "one small letter (a-z)", test: (p: string) => /[a-z]/.test(p) },
  { label: "one number (0-9)", test: (p: string) => /[0-9]/.test(p) },
  { label: "one special character (e.g. ! @ # $ %)", test: (p: string) => /[^A-Za-z0-9\s]/.test(p) },
];
