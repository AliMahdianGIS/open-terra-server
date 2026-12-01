import { BoundingSphere, Cesium3DTileset, type Viewer } from "cesium";

import { fetchLayers } from "./api";

/**
 * Loads every layer's 3D Tiles tileset onto the globe and flies the camera to fit them all.
 * A layer that fails to load is logged and skipped; the others still show.
 */
export async function showAllLayers(viewer: Viewer): Promise<void> {
  const layers = await fetchLayers();

  const results = await Promise.allSettled(
    layers.map((layer) => Cesium3DTileset.fromUrl(layer.tileset_url)),
  );

  // The map may have been closed while the tilesets were loading.
  if (viewer.isDestroyed()) return;

  const tilesets: Cesium3DTileset[] = [];
  results.forEach((result, i) => {
    if (result.status === "fulfilled") {
      tilesets.push(viewer.scene.primitives.add(result.value));
    } else {
      console.error(`Layer "${layers[i].name}" failed to load:`, result.reason);
    }
  });

  if (tilesets.length > 0) {
    viewer.camera.flyToBoundingSphere(
      BoundingSphere.fromBoundingSpheres(tilesets.map((tileset) => tileset.boundingSphere)),
    );
  }
}
