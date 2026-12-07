import { useEffect, useRef, useState } from "react";

import type { UploadPhase } from "@/components/upload/UploadStatus";
import type Job from "@/entities/jobs/Job";
import type LayerUpload from "@/entities/layers/LayerUpload";
import useAddLayer, { type UploadProgress } from "@/hooks/layers/useAddLayer";
import useJob from "@/hooks/jobs/useJob";
import { isCancel } from "@/services/api-client";

/**
 * Uploads a layer and follows its conversion job. `phase` says where it stands; `abort`
 * stops a running upload, which then reads as idle so it can be started again.
 */
const useLayerUpload = () => {
  const [progress, setProgress] = useState<UploadProgress>({ fraction: 0 });
  const abortRef = useRef<AbortController | null>(null);
  const addLayer = useAddLayer();
  const job = useJob(addLayer.data?.id).data ?? addLayer.data;

  useEffect(() => () => abortRef.current?.abort(), []);

  const start = (upload: LayerUpload) => {
    const controller = new AbortController();
    abortRef.current = controller;
    setProgress({ fraction: 0 });
    addLayer.mutate(
      { upload, onUploadProgress: setProgress, signal: controller.signal },
      {
        onError: (error) => {
          if (isCancel(error)) addLayer.reset();
        },
        onSettled: () => {
          abortRef.current = null;
        },
      },
    );
  };

  const abort = () => abortRef.current?.abort();

  const phase: UploadPhase = addLayer.isPending
    ? { kind: "uploading", ...progress }
    : addLayer.isError
      ? { kind: "error", message: addLayer.error.message }
      : jobPhase(job);

  return { phase, start, abort };
};

export default useLayerUpload;

// A cancelled job reads as idle, so the same upload can be started again.
const jobPhase = (job: Job | undefined): UploadPhase => {
  if (!job || job.status === "cancelled") return { kind: "idle" };
  if (job.status === "succeeded") return { kind: "done", job };
  if (job.status === "failed") return { kind: "error", message: job.error };
  return { kind: "converting", job };
};
