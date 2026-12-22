const API_ROOT = "/api/v1"

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public code: string,
  ) {
    super(message)
  }
}

export async function request(path: string, options?: RequestInit): Promise<Response> {
  const response = await fetch(`${API_ROOT}${path}`, {
    ...options,
    headers: options?.body instanceof FormData
      ? options.headers
      : { "Content-Type": "application/json", ...options?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.error
    throw new ApiError(detail?.message ?? "Something went wrong.", response.status, detail?.code ?? "error")
  }
  return response
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await request(path, options)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export async function apiVideo(path: string, options: RequestInit): Promise<Blob> {
  const response = await request(path, options)
  if (!response.headers.get("Content-Type")?.startsWith("video/mp4")) {
    throw new Error("The app could not load a playable preview. Try again.")
  }
  return response.blob()
}

