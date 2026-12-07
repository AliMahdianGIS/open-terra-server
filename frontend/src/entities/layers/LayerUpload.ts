/** What the upload form sends to POST /api/layers/ once the zip is on the server. */
export default interface LayerUpload {
  /** ID of the finished tus upload of the zip. */
  upload: string;
  title: string;
  crs?: string;
  up_axis?: "z" | "y";
  axis_order?: "auto" | "xy" | "crs";
  height_offset?: number;
}
