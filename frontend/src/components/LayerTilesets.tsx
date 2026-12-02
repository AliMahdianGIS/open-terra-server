import type { Viewer } from "cesium";
import { useEffect, useRef } from "react";

import useLayers from "@/hooks/useLayers";
import { loadTilesets, showTilesets } from "@/services/tilesets";
import useMapStore from "@/store";

/**
 * Shows every layer's tileset on the map. Renders nothing.
 * Layers that appear later (e.g. a new upload) are added too, and the camera flies to
 * whatever was just added: all layers on first load, the new layer after an upload.
 */
const LayerTilesets = () => {
  const viewer = useMapStore((s) => s.viewer);
  const { data: layers, error } = useLayers();
  // Names of the layers already put on this viewer.
  const shown = useRef<{ viewer?: Viewer; names: Set<string> }>({ names: new Set() });

  useEffect(() => {
    if (error) console.error("Could not load layers:", error);
  }, [error]);

  useEffect(() => {
    if (!viewer || !layers) return;
    if (shown.current.viewer !== viewer) shown.current = { viewer, names: new Set() };

    const added = layers.filter((layer) => !shown.current.names.has(layer.name));
    if (added.length === 0) return;
    for (const layer of added) shown.current.names.add(layer.name);
    loadTilesets(added).then((tilesets) => showTilesets(viewer, tilesets));
  }, [viewer, layers]);

  return null;
};

export default LayerTilesets;
