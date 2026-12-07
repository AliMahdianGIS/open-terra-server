import { useQuery } from "@tanstack/react-query";

import type Layer from "@/entities/layers/Layer";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<Layer>("/layers/");

const useLayers = () =>
  useQuery<Layer[], Error>({
    queryKey: ["layers"],
    queryFn: () => apiClient.getAll(),
  });

export default useLayers;
