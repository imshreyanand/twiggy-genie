export const API = (
  import.meta.env.VITE_API_URL || "http://localhost:8000"
).replace(/\/$/, "");
export class ApiError extends Error {
  code: string;
  constructor(message: string, code: string) {
    super(message);
    this.code = code;
  }
}
export async function api<T>(
  path: string,
  token?: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(API + path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...init.headers,
    },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.ok === false)
    throw new ApiError(
      (Array.isArray(data.error?.details) && data.error.details.length
        ? data.error.details
            .map(
              (d: { field: string; message: string }) =>
                d.field.replace(/^body\./, "") + ": " + d.message,
            )
            .join(". ")
        : data.error?.message) ||
        (typeof data.detail === "string"
          ? data.detail
          : "Request failed. Please check the input or try again."),
      data.error?.code || String(response.status),
    );
  return data as T;
}
export async function readEvents(
  response: Response,
  onEvent: (type: string, data: any) => void,
) {
  if (!response.ok) throw new Error("Connection failed. Please try again.");
  if (!response.body) throw new Error("Streaming is unavailable.");
  const reader = response.body.getReader(),
    decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    buffer = buffer.replace(/\r\n/g, "\n");
    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const type =
        block
          .split("\n")
          .find((v) => v.startsWith("event:"))
          ?.slice(6)
          .trim() || "message";
      const payload = block
        .split("\n")
        .filter((v) => v.startsWith("data:"))
        .map((v) => v.slice(5).trim())
        .join("\n");
      if (payload) onEvent(type, JSON.parse(payload));
    }
    if (done) break;
  }
}
