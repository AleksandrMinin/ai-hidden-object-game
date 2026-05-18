import type { ClickResult, GameSession, LeaderboardRow, Level, LevelObject, Stats, User } from "@/lib/types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function getUserId() {
  if (typeof window === "undefined") {
    return "anonymous";
  }
  return window.localStorage.getItem("hidden-object-user-id") || "anonymous";
}

export function getUsername() {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem("hidden-object-username") || "";
}

export function saveUser(user: User) {
  window.localStorage.setItem("hidden-object-user-id", user.id);
  window.localStorage.setItem("hidden-object-username", user.username);
}

export function clearUser() {
  window.localStorage.removeItem("hidden-object-user-id");
  window.localStorage.removeItem("hidden-object-username");
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("x-user-id", getUserId());
  if (init.body && !(init.body instanceof FormData)) {
    headers.set("content-type", "application/json");
  }
  const response = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  if (!response.ok) {
    const raw = await response.text();
    let message = raw;
    try {
      const parsed = JSON.parse(raw);
      message = parsed.detail || raw;
    } catch {
      message = raw;
    }
    throw new Error(message || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function imageUrl(path: string) {
  return path.startsWith("http") ? path : `${API_URL}${path}`;
}

export type ProcessingOptions = {
  requested_segments: number;
  process_all_segments: boolean;
};

export const api = {
  loginUsername: (username: string) => request<User>("/auth/login", { method: "POST", body: JSON.stringify({ username }) }),
  registerUsername: (username: string) => request<User>("/auth/register", { method: "POST", body: JSON.stringify({ username }) }),
  me: () => request<User>("/me"),
  levels: () => request<Level[]>("/levels"),
  level: (id: string) => request<Level>(`/levels/${id}`),
  createLevel: (title: string, image: File, options: ProcessingOptions) => {
    const form = new FormData();
    form.set("title", title);
    form.set("image", image);
    form.set("requested_segments", String(options.requested_segments));
    form.set("process_all_segments", String(options.process_all_segments));
    return request<Level>("/levels", { method: "POST", body: form });
  },
  deleteLevel: (id: string) => request<{ ok: true }>(`/levels/${id}`, { method: "DELETE" }),
  patchLevel: (id: string, body: Partial<Pick<Level, "title">>) =>
    request<Level>(`/levels/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  processLevel: (id: string, options: ProcessingOptions) =>
    request<Level>(`/levels/${id}/process`, { method: "POST", body: JSON.stringify(options) }),
  stopLevel: (id: string, keepObjects = true) =>
    request<Level>(`/levels/${id}/stop`, { method: "POST", body: JSON.stringify({ keep_objects: keepObjects }) }),
  patchObject: (id: string, body: Partial<Pick<LevelObject, "is_active" | "display_name">>) =>
    request<LevelObject>(`/objects/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  startSession: (levelId: string) =>
    request<GameSession>("/game-sessions", { method: "POST", body: JSON.stringify({ level_id: levelId }) }),
  click: (sessionId: string, body: { object_id: string; x: number; y: number; time_spent_ms?: number }) =>
    request<ClickResult>(`/game-sessions/${sessionId}/click`, { method: "POST", body: JSON.stringify(body) }),
  skip: (sessionId: string) => request<ClickResult>(`/game-sessions/${sessionId}/skip`, { method: "POST" }),
  finish: (sessionId: string) => request<GameSession>(`/game-sessions/${sessionId}/finish`, { method: "POST" }),
  stats: () => request<Stats>("/me/stats"),
  leaderboard: () => request<LeaderboardRow[]>("/leaderboard")
};
