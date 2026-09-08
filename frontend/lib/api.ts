const configuredApiOrigin = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "";

function usesLocalProxy(): boolean {
  return !configuredApiOrigin || configuredApiOrigin.startsWith("http://");
}

export function apiUrl(path: string): string {
  return usesLocalProxy() ? path : `${configuredApiOrigin}${path}`;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(apiUrl(path), {
      ...init,
      signal: init?.signal ?? controller.signal,
      credentials: "include",
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
    const body = (await response.json().catch(() => null)) as { detail?: unknown; code?: unknown } | T | null;
    if (!response.ok) {
      const detail = body && typeof body === "object" && "detail" in body && typeof body.detail === "string"
        ? body.detail
        : body && typeof body === "object" && "detail" in body && Array.isArray(body.detail)
          ? body.detail.map((item) => typeof item === "object" && item && "msg" in item && typeof item.msg === "string" ? item.msg : "Invalid request data").join("; ")
        : response.status === 401
          ? "Authentication required"
          : response.status === 403
            ? "You do not have permission to perform this action"
            : response.status === 404
              ? "Resource not found"
              : "The request could not be completed";
      const code = body && typeof body === "object" && "code" in body && typeof body.code === "string" ? body.code : undefined;
      throw new ApiError(detail, response.status, code);
    }
    return body as T;
  } finally {
    clearTimeout(timeout);
  }
}
