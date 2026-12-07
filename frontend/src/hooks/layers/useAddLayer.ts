import { useMutation, useQueryClient } from "@tanstack/react-query";

import type Job from "@/entities/jobs/Job";
import type LayerUpload from "@/entities/layers/LayerUpload";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<Job>("/layers/");

/**
 * Publishes uploaded files as a layer. The server answers with the queued conversion job,
 * which is added to the cached job list so the layers panel shows it at once.
 */
const useAddLayer = () => {
  const queryClient = useQueryClient();

  return useMutation<Job, Error, LayerUpload>({
    mutationFn: (upload) => apiClient.post(upload),
    onSuccess: (job) => {
      queryClient.setQueryData<Job[]>(["jobs"], (jobs = []) => [...jobs, job]);
    },
  });
};

export default useAddLayer;
