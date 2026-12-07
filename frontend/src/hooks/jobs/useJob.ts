import { useQuery, useQueryClient } from "@tanstack/react-query";

import { type default as Job, isActive } from "@/entities/jobs/Job";
import { jobsClient } from "@/hooks/jobs/useJobs";

/** One job, refreshed until it finishes; then the layers and the job list reload. */
const useJob = (id: string | undefined) => {
  const queryClient = useQueryClient();

  return useQuery<Job, Error>({
    queryKey: ["jobs", id],
    queryFn: async () => {
      const job = await jobsClient.get(id);
      if (!isActive(job)) {
        void queryClient.invalidateQueries({ queryKey: ["layers"] });
        void queryClient.invalidateQueries({ queryKey: ["jobs"], exact: true });
      }
      return job;
    },
    enabled: id !== undefined,
    refetchInterval: (query) => (query.state.data && !isActive(query.state.data) ? false : 1500),
  });
};

export default useJob;
