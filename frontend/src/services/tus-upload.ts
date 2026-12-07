import { DetailedError, Upload } from "tus-js-client";

export interface UploadProgress {
  /** 0..1; it reaches 1 when the file is sent. */
  fraction: number;
  /** Bytes per second, once it can be told. */
  rate?: number;
  /** Seconds left, once it can be told. */
  estimated?: number;
}

/** tusd, proxied under the app's origin (by Vite in development). */
const ENDPOINT = "/files/";
/** Smaller requests than the whole file, so proxies with body limits let them through. */
const CHUNK_SIZE = 64 * 1024 ** 2;
const RATE_WINDOW_MS = 5000;
const REPORT_EVERY_MS = 250;

/**
 * Sends a file to tusd and gives its upload ID. It continues where it stopped: after
 * `pause()`, after a failed request (retried, or `start()` again), and after a page reload
 * when the same file is picked again, since tus-js-client keeps unfinished uploads in
 * localStorage.
 */
export class FileUpload {
  private readonly upload: Upload;
  private readonly onProgress: (progress: UploadProgress) => void;
  private readonly size: number;
  private sent = 0;
  private stopped = true;
  private lookedUp = false;
  private samples: { time: number; bytes: number }[] = [];
  private lastReport = 0;
  private done?: Promise<string>;
  private settle?: { resolve: (id: string) => void; reject: (error: Error) => void };

  constructor(file: File, onProgress: (progress: UploadProgress) => void) {
    this.onProgress = onProgress;
    this.size = file.size;
    this.upload = new Upload(file, {
      endpoint: ENDPOINT,
      chunkSize: CHUNK_SIZE,
      retryDelays: [0, 1000, 3000, 5000, 10000, 20000],
      // Create the upload in an empty request, so its URL is known before any data is
      // sent. Sending the first chunk with it (uploadDataDuringCreation) leaves no URL when
      // that request is paused, and resuming would start over. tusd keeps the bytes of an
      // interrupted request, so a pause mid-chunk resumes from there.
      uploadDataDuringCreation: false,
      removeFingerprintOnSuccess: true,
      metadata: { filename: file.name },
      onProgress: (bytes) => {
        this.sent = bytes;
        this.report();
      },
      onSuccess: () => {
        this.sent = this.size;
        this.report(true);
        this.finish(this.upload.url?.split("/").pop() ?? "");
      },
      onError: (error) => {
        this.stopped = true;
        this.finish(new Error(errorMessage(error)));
      },
    });
  }

  /**
   * Starts, or continues after a pause or failure. Resolves with the upload ID; until it
   * settles, every call gives the same promise.
   */
  start(): Promise<string> {
    const done = (this.done ??= new Promise<string>((resolve, reject) => {
      this.settle = { resolve, reject };
    }));
    this.stopped = false;
    this.samples = [];
    this.report(true);
    void this.begin();
    return done;
  }

  /** Stops sending; tusd keeps what it has, so `start()` continues from there. */
  pause(): void {
    this.stopped = true;
    void this.upload.abort();
    this.samples = [];
    this.report(true);
  }

  /** Stops and deletes the upload from tusd. */
  cancel(): void {
    this.stopped = true;
    void this.upload.abort(true).catch(() => undefined);
    this.finish(new Error("Cancelled."));
  }

  private async begin(): Promise<void> {
    if (!this.lookedUp) {
      this.lookedUp = true;
      try {
        const previous = await this.upload.findPreviousUploads();
        const latest = previous.sort((a, b) => a.creationTime.localeCompare(b.creationTime)).pop();
        if (latest) this.upload.resumeFromPreviousUpload(latest);
      } catch {
        // No localStorage: start from the beginning.
      }
    }
    if (!this.stopped) this.upload.start();
  }

  private finish(outcome: string | Error): void {
    const settle = this.settle;
    this.done = this.settle = undefined;
    if (outcome instanceof Error) settle?.reject(outcome);
    else settle?.resolve(outcome);
  }

  private report(force = false): void {
    const now = performance.now();
    if (!force && now - this.lastReport < REPORT_EVERY_MS) return;
    this.lastReport = now;
    this.samples.push({ time: now, bytes: this.sent });
    while (this.samples.length > 2 && now - this.samples[0].time > RATE_WINDOW_MS) {
      this.samples.shift();
    }
    const first = this.samples[0];
    const seconds = (now - first.time) / 1000;
    const rate = !this.stopped && seconds >= 1 ? (this.sent - first.bytes) / seconds : undefined;
    this.onProgress({
      fraction: this.size ? this.sent / this.size : 1,
      rate,
      estimated: rate ? (this.size - this.sent) / rate : undefined,
    });
  }
}

/** The server's `{"detail": ...}` message when there is one. */
const errorMessage = (error: Error): string => {
  if (error instanceof DetailedError) {
    const response = error.originalResponse;
    if (!response) return "Could not reach the upload server.";
    try {
      const detail = (JSON.parse(response.getBody()) as { detail?: unknown }).detail;
      if (typeof detail === "string") return detail;
    } catch {
      // Not JSON.
    }
    return `The upload failed (HTTP ${response.getStatus()}).`;
  }
  return `The upload failed: ${error.message}`;
};
