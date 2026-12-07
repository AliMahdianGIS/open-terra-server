import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import type CrsInfo from "@/entities/map/CrsInfo";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<CrsInfo>("/crs/");

/** Describes the CRS typed so far, checked by the server once typing pauses. */
const useCrsInfo = (text: string) => {
  const [query, setQuery] = useState(text.trim());
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 400);
    return () => clearTimeout(timer);
  }, [text]);

  return useQuery<CrsInfo, Error>({
    queryKey: ["crs", query],
    queryFn: ({ signal }) => apiClient.get(undefined, { params: { q: query }, signal }),
    enabled: query !== "",
    staleTime: Infinity,
    retry: false,
  });
};

export default useCrsInfo;
