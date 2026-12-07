import { useQuery } from "@tanstack/react-query";

import { checkZip } from "@/services/zip-check";

/** Checks a chosen zip in the browser before it is uploaded. */
const useZipCheck = (file: File | null) =>
  useQuery({
    queryKey: ["zip-check", file?.name, file?.size, file?.lastModified],
    queryFn: () => checkZip(file!),
    enabled: file !== null,
    staleTime: Infinity,
    retry: false,
  });

export default useZipCheck;
