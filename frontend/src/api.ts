export interface MapConfig {
  cesium_ion_token: string;
}

export async function fetchMapConfig(): Promise<MapConfig> {
  const response = await fetch("/api/map-config/");
  if (!response.ok) {
    throw new Error(`map-config request failed: ${response.status}`);
  }
  return response.json();
}

export interface LayerInfo {
  name: string;
  title: string;
  epsg_code: number | null;
  tileset_url: string;
}

export async function fetchLayers(): Promise<LayerInfo[]> {
  const response = await fetch("/api/layers/");
  if (!response.ok) {
    throw new Error(`layers request failed: ${response.status}`);
  }
  return response.json();
}

export interface LayerCreated extends LayerInfo {
  warnings: string[];
}

export interface LayerUpload {
  file: File;
  title: string;
  crs?: string;
  up_axis?: "z" | "y";
  axis_order?: "auto" | "xy" | "crs";
  height_offset?: number;
}

/**
 * Uploads a zip of OBJ files and waits while the server converts it.
 * Uses XMLHttpRequest because fetch can't report upload progress.
 * `onUploadProgress` gets 0..1; it reaches 1 when the server starts converting.
 */
export function uploadLayer(
  upload: LayerUpload,
  onUploadProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<LayerCreated> {
  const form = new FormData();
  form.append("file", upload.file);
  form.append("title", upload.title);
  if (upload.crs) form.append("crs", upload.crs);
  if (upload.up_axis) form.append("up_axis", upload.up_axis);
  if (upload.axis_order) form.append("axis_order", upload.axis_order);
  if (upload.height_offset) form.append("height_offset", String(upload.height_offset));

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/layers/");
    // Needed when the browser has a Django session (e.g. logged in to /admin/): DRF then
    // checks CSRF and rejects the upload, before reading it, without this header.
    const csrfToken = getCookie("csrftoken");
    if (csrfToken) xhr.setRequestHeader("X-CSRFToken", csrfToken);
    xhr.responseType = "json";
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onUploadProgress(event.loaded / event.total);
    };
    xhr.upload.onload = () => onUploadProgress(1);
    xhr.onload = () => {
      if (xhr.status === 201) resolve(xhr.response as LayerCreated);
      else reject(new Error(errorMessage(xhr.status, xhr.response)));
    };
    xhr.onerror = () => reject(new Error("Could not reach the server."));
    xhr.onabort = () => reject(new DOMException("Upload cancelled", "AbortError"));
    signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(form);
  });
}

function getCookie(name: string): string | undefined {
  const prefix = `${name}=`;
  const cookie = document.cookie.split("; ").find((c) => c.startsWith(prefix));
  return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : undefined;
}

/** DRF errors are {"detail": "..."} or {"field": ["...", ...], ...}. */
function errorMessage(status: number, body: unknown): string {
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
  return `Upload failed (HTTP ${status}).`;
}
