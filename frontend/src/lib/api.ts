const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const authToken =
    token !== undefined
      ? token
      : typeof window !== "undefined"
      ? localStorage.getItem("apptesthub_access_token")
      : null;

  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(
      `Cannot reach backend server (${API_BASE}). Ensure the FastAPI server is running.`,
      0
    );
  }

  // Silent refresh on 401 so user stays logged in until explicit logout
  if (
    res.status === 401 &&
    token === undefined &&
    typeof window !== "undefined" &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh")
  ) {
    const refreshToken = localStorage.getItem("apptesthub_refresh_token");
    if (refreshToken) {
      try {
        const refreshRes = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (refreshRes.ok) {
          const data = (await refreshRes.json()) as {
            access_token: string;
            refresh_token?: string;
          };
          localStorage.setItem("apptesthub_access_token", data.access_token);
          if (data.refresh_token) {
            localStorage.setItem("apptesthub_refresh_token", data.refresh_token);
          }
          headers.set("Authorization", `Bearer ${data.access_token}`);
          res = await fetch(`${API_BASE}${path}`, {
            ...options,
            headers,
          });
        }
      } catch {
        // fall through to normal error handling
      }
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || JSON.stringify(errBody);
    } catch {
      // ignore parse failure
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) {
    return {} as T;
  }

  return res.json() as Promise<T>;
}

export function getDownloadUrl(path: string): string {
  return `${API_BASE}${path}`;
}
