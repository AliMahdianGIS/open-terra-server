import { useQuery, useQueryClient } from "@tanstack/react-query";

import { type default as Job, isActive } from "@/entities/jobs/Job";
import APIClient from "@/services/api-client";

export const jobsClient = new APIClient<Job>("/jobs/");

/**
 * Jobs still converting and failed ones not yet dismissed, refreshed while any is converting.
 * When a job leaves the list it has become a layer (or was cancelled), so the layers reload.
 */
const useJobs = () => {
  const queryClient = useQueryClient();

  return useQuery<Job[], Error>({
    queryKey: ["jobs"],
    queryFn: async () => {
      const before = queryClient.getQueryData<Job[]>(["jobs"]) ?? [];
      const jobs = await jobsClient.getAll();
      const ids = new Set(jobs.map((job) => job.id));
      if (before.some((job) => isActive(job) && !ids.has(job.id)))
        void queryClient.invalidateQueries({ queryKey: ["layers"] });
      return jobs;
    },
    refetchInterval: (query) => (query.state.data?.some(isActive) ? 1500 : false),
  });
};

export default useJobs;
