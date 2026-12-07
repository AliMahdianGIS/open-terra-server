import type Layer from "@/entities/layers/Layer";

/** A background conversion of an uploaded zip into a layer, as /api/jobs/ returns it. */
export default interface Job {
  id: string;
  title: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  /** What the job is doing now; empty once it has finished. */
  step: string;
  /** 0..1, a rough estimate. */
  progress: number;
  error: string;
  warnings: string[];
  /** The new layer, once the job has succeeded. */
  layer: Layer | null;
}

export const isActive = (job: Job): boolean => job.status === "queued" || job.status === "running";
