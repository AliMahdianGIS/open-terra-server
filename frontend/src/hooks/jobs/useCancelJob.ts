import { useMutation, useQueryClient } from "@tanstack/react-query";

import { jobsClient } from "@/hooks/jobs/useJobs";

/** Cancels a converting job, or dismisses a finished one. */
const useCancelJob = () => {
  const queryClient = useQueryClient();

  return useMutation<void, Error, string>({
    mutationFn: (id) => jobsClient.delete(id),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  });
};

export default useCancelJob;
