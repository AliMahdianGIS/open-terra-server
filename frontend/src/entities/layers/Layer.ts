export default interface Layer {
  name: string;
  title: string;
  epsg_code: number | null;
  tileset_url: string;
}
