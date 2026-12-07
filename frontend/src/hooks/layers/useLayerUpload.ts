import { useEffect, useRef, useState } from "react";

import type { UploadPhase } from "@/components/upload/UploadStatus";
import type Job from "@/entities/jobs/Job";
import type LayerUpload from "@/entities/layers/LayerUpload";
import useAddLayer from "@/hooks/layers/useAddLayer";
import useJob from "@/hooks/jobs/useJob";
import { FileUpload, type UploadProgress } from "@/services/tus-upload";

export type LayerFields = Omit<LayerUpload, "upload">;

interface Transfer {
  file: File;
  upload: FileUpload;
}

/**
 * Uploads a zip through tusd, publishes it as a layer and follows the conversion
 * job. `phase` says where it stands. The upload can be paused and resumed; after a failure,
 * `start` with the same file continues it. `abort` cancels it, deleting what was sent, and
 * it then reads as idle so it can be started again.
 */
const useLayerUpload = () => {
  const [progress, setProgress] = useState<UploadProgress | null>(null);
  const [paused, setPaused] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const transfer = useRef<Transfer | null>(null);
  const addLayer = useAddLayer();
  const job = useJob(addLayer.data?.id).data ?? addLayer.data;

  // Closing the panel keeps what tusd has, so picking the same file again continues.
  useEffect(() => () => transfer.current?.upload.pause(), []);

  const start = async (file: File, fields: LayerFields) => {
    if (transfer.current?.file !== file) {
      transfer.current?.upload.cancel();
      const entry = { file } as Transfer;
      entry.upload = new FileUpload(file, (p) => {
        if (transfer.current === entry) setProgress(p);
      });
      transfer.current = entry;
    }
    const current = transfer.current;
    addLayer.reset();
    setSendError(null);
    setPaused(false);
    let upload: string;
    try {
      upload = await current.upload.start();
    } catch (error) {
      if (transfer.current === current) {
        setProgress(null);
        setSendError(error instanceof Error ? error.message : String(error));
      }
      return;
    }
    if (transfer.current !== current) return;
    setProgress(null);
    addLayer.mutate(
      { ...fields, upload },
      {
        // The upload now belongs to the layer; a new start sends the file again.
        onSuccess: () => {
          if (transfer.current === current) transfer.current = null;
        },
      },
    );
  };

  const pause = () => {
    transfer.current?.upload.pause();
    setPaused(true);
  };

  const resume = () => {
    // The promise `start` waits for carries on; this gives the same one.
    void transfer.current?.upload.start();
    setPaused(false);
  };

  const abort = () => {
    const current = transfer.current;
    transfer.current = null;
    current?.upload.cancel();
    setProgress(null);
    setPaused(false);
  };

  const phase: UploadPhase = progress
    ? { kind: "uploading", ...progress, paused }
    : sendError !== null
      ? { kind: "error", message: sendError }
      : addLayer.isPending
        ? { kind: "uploading", fraction: 1, paused: false }
        : addLayer.isError
          ? { kind: "error", message: addLayer.error.message }
          : jobPhase(job);

  return { phase, start, pause, resume, abort };
};

export default useLayerUpload;

// A cancelled job reads as idle, so the same upload can be started again.
const jobPhase = (job: Job | undefined): UploadPhase => {
  if (!job || job.status === "cancelled") return { kind: "idle" };
  if (job.status === "succeeded") return { kind: "done", job };
  if (job.status === "failed") return { kind: "error", message: job.error };
  return { kind: "converting", job };
};
