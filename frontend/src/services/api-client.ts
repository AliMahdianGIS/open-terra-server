import axios, { type AxiosRequestConfig, isAxiosError } from "axios";

const axiosInstance = axios.create({
  baseURL: "/api",
  // Needed when the browser has a Django session (e.g. logged in to /admin/): DRF then
  // checks CSRF on unsafe requests and rejects them without this header.
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
});

// Turn failed requests into Errors with a readable message. Cancelled requests pass
// through unchanged so callers can tell them apart with `isCancel`.
axiosInstance.interceptors.response.use(undefined, (error: unknown) => {
  if (axios.isCancel(error)) return Promise.reject(error);
  return Promise.reject(new Error(errorMessage(error)));
});

/** True when the request was cancelled through its AbortSignal. */
export const isCancel = axios.isCancel;

/** A client for one API collection, such as `/layers/`. Endpoints end with a slash. */
class APIClient<T> {
  endpoint: string;

  constructor(endpoint: string) {
    this.endpoint = endpoint;
  }

  getAll = (config?: AxiosRequestConfig) =>
    axiosInstance.get<T[]>(this.endpoint, config).then((res) => res.data);

  /** One item by id, or the endpoint itself for single-object endpoints. */
  get = (id?: string, config?: AxiosRequestConfig) =>
    axiosInstance
      .get<T>(id === undefined ? this.endpoint : `${this.endpoint}${id}/`, config)
      .then((res) => res.data);

  post = <TResponse = T>(data: unknown, config?: AxiosRequestConfig) =>
    axiosInstance.post<TResponse>(this.endpoint, data, config).then((res) => res.data);

  delete = (id: string, config?: AxiosRequestConfig) =>
    axiosInstance.delete(`${this.endpoint}${id}/`, config).then(() => undefined);
}

export default APIClient;

/** DRF errors are {"detail": "..."} or {"field": ["...", ...], ...}. */
function errorMessage(error: unknown): string {
  if (!isAxiosError(error)) return String(error);
  if (!error.response) return "Could not reach the server.";
  const body: unknown = error.response.data;
  if (body && typeof body === "object") {
    const entries = Object.entries(body as Record<string, unknown>);
    if (entries.length > 0) {
      return entries
        .map(([field, value]) => {
          const text = Array.isArray(value) ? value.join(" ") : String(value);
          return field === "detail" || field === "non_field_errors" ? text : `${field}: ${text}`;
        })
        .join("\n");
    }
  }
  return `Request failed (HTTP ${error.response.status}).`;
}
