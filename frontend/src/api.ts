export interface MapConfig {
  cesium_ion_token: string;
}

export async function fetchMapConfig(): Promise<MapConfig> {
  const response = await fetch("/api/map-config/");
  if (!response.ok) {
    throw new Error(`map-config request failed: ${response.status}`);
  }
  return response.json();
}

export interface LayerInfo {
  name: string;
  title: string;
  epsg_code: number | null;
  tileset_url: string;
}

export async function fetchLayers(): Promise<LayerInfo[]> {
  const response = await fetch("/api/layers/");
  if (!response.ok) {
    throw new Error(`layers request failed: ${response.status}`);
  }
  return response.json();
}
