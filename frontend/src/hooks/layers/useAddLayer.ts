import { useMutation, useQueryClient } from "@tanstack/react-query";

import type Job from "@/entities/jobs/Job";
import type LayerUpload from "@/entities/layers/LayerUpload";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<Job>("/layers/");

export interface UploadProgress {
  /** 0..1; it reaches 1 when the upload is sent. */
  fraction: number;
  /** Bytes per second, once the browser can tell. */
  rate?: number;
  /** Seconds left, once the browser can tell. */
  estimated?: number;
}

interface AddLayerVariables {
  upload: LayerUpload;
  onUploadProgress?: (progress: UploadProgress) => void;
  signal?: AbortSignal;
}

/**
 * Uploads a zip of OBJ files. The server answers with the queued conversion job, which is
 * added to the cached job list so the layers panel shows it at once.
 */
const useAddLayer = () => {
  const queryClient = useQueryClient();

  return useMutation<Job, Error, AddLayerVariables>({
    mutationFn: ({ upload, onUploadProgress, signal }) =>
      apiClient.post(toFormData(upload), {
        signal,
        onUploadProgress: (event) => {
          if (event.total)
            onUploadProgress?.({
              fraction: event.loaded / event.total,
              rate: event.rate,
              estimated: event.estimated,
            });
        },
      }),
    onSuccess: (job) => {
      queryClient.setQueryData<Job[]>(["jobs"], (jobs = []) => [...jobs, job]);
    },
  });
};

export default useAddLayer;

const toFormData = (upload: LayerUpload): FormData => {
  const form = new FormData();
  form.append("file", upload.file);
  form.append("title", upload.title);
  if (upload.crs) form.append("crs", upload.crs);
  if (upload.up_axis) form.append("up_axis", upload.up_axis);
  if (upload.axis_order) form.append("axis_order", upload.axis_order);
  if (upload.height_offset) form.append("height_offset", String(upload.height_offset));
  return form;
};
