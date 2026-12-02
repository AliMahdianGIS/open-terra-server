/** What the upload form sends to POST /api/layers/. */
export default interface LayerUpload {
  file: File;
  title: string;
  crs?: string;
  up_axis?: "z" | "y";
  axis_order?: "auto" | "xy" | "crs";
  height_offset?: number;
}
