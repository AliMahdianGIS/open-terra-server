import { useMutation, useQueryClient } from "@tanstack/react-query";

import type Layer from "@/entities/Layer";
import type LayerUpload from "@/entities/LayerUpload";
import type PublishedLayer from "@/entities/PublishedLayer";
import APIClient from "@/services/api-client";

const apiClient = new APIClient<Layer>("/layers/");

interface AddLayerVariables {
  upload: LayerUpload;
  /** Gets 0..1; it reaches 1 when the upload is sent and the server starts converting. */
  onUploadProgress?: (fraction: number) => void;
  signal?: AbortSignal;
}

/**
 * Uploads a zip of OBJ files and waits while the server converts it.
 * On success the new layer is added to the cached layer list, so the map shows it.
 */
const useAddLayer = () => {
  const queryClient = useQueryClient();

  return useMutation<PublishedLayer, Error, AddLayerVariables>({
    mutationFn: ({ upload, onUploadProgress, signal }) =>
      apiClient.post<PublishedLayer>(toFormData(upload), {
        signal,
        onUploadProgress: (event) => {
          if (event.total) onUploadProgress?.(event.loaded / event.total);
        },
      }),
    onSuccess: (layer) => {
      queryClient.setQueryData<Layer[]>(["layers"], (layers = []) => [
        ...layers.filter((l) => l.name !== layer.name),
        layer,
      ]);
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
