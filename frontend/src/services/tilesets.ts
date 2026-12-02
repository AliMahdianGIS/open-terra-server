import { BoundingSphere, Cesium3DTileset, type Viewer } from "cesium";

import type Layer from "@/entities/Layer";

/**
 * Loads the layers' 3D Tiles tilesets in parallel.
 * A layer that fails to load is logged and skipped; the others are still returned.
 */
export const loadTilesets = async (layers: Layer[]): Promise<Cesium3DTileset[]> => {
  const results = await Promise.allSettled(
    layers.map((layer) => Cesium3DTileset.fromUrl(layer.tileset_url)),
  );
  const tilesets: Cesium3DTileset[] = [];
  results.forEach((result, i) => {
    if (result.status === "fulfilled") tilesets.push(result.value);
    else console.error(`Layer "${layers[i].name}" failed to load:`, result.reason);
  });
  return tilesets;
};

/** Adds tilesets to the globe and flies the camera to fit them all. */
export const showTilesets = (viewer: Viewer, tilesets: Cesium3DTileset[]): void => {
  if (viewer.isDestroyed() || tilesets.length === 0) return;
  for (const tileset of tilesets) viewer.scene.primitives.add(tileset);
  viewer.camera.flyToBoundingSphere(
    BoundingSphere.fromBoundingSpheres(tilesets.map((tileset) => tileset.boundingSphere)),
  );
};
