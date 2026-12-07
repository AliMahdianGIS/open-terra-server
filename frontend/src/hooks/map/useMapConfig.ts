import { useQuery } from "@tanstack/react-query";

import type MapConfig from "@/entities/map/MapConfig";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<MapConfig>("/map-config/");

const useMapConfig = () =>
  useQuery<MapConfig, Error>({
    queryKey: ["map-config"],
    queryFn: () => apiClient.get(),
    // The map is built once from this; a refetch must not rebuild it.
    staleTime: Infinity,
    // Without a backend the map falls back to OpenStreetMap, so don't keep it waiting.
    retry: false,
  });

export default useMapConfig;
