import type { Viewer } from "cesium";
import { useEffect, useRef } from "react";

import useLayers from "@/hooks/layers/useLayers";
import { loadTilesets, showTilesets } from "@/services/tilesets";
import useMapStore from "@/store";

/**
 * Shows every layer's tileset on the map and puts it in the map store. Renders nothing.
 * Layers that appear later (e.g. a new upload) are added too, and the camera flies to
 * whatever was just added: all layers on first load, the new layer after an upload.
 * Layers turned off in the layers panel stay on the map but are hidden.
 */
const LayerTilesets = () => {
  const viewer = useMapStore((s) => s.viewer);
  const tilesets = useMapStore((s) => s.tilesets);
  const hiddenLayers = useMapStore((s) => s.hiddenLayers);
  const addTilesets = useMapStore((s) => s.addTilesets);
  const { data: layers, error } = useLayers();
  // Names of the layers already requested for this viewer, loaded or not.
  const requested = useRef<{ viewer?: Viewer; names: Set<string> }>({ names: new Set() });

  useEffect(() => {
    if (error) console.error("Could not load layers:", error);
  }, [error]);

  useEffect(() => {
    if (!viewer || !layers) return;
    if (requested.current.viewer !== viewer) requested.current = { viewer, names: new Set() };
    const current = requested.current;

    const added = layers.filter((layer) => !current.names.has(layer.name));
    if (added.length === 0) return;
    for (const layer of added) current.names.add(layer.name);
    loadTilesets(added).then((loaded) => {
      if (requested.current !== current) return;
      const hidden = useMapStore.getState().hiddenLayers;
      for (const [name, tileset] of loaded) tileset.show = !hidden.has(name);
      addTilesets(loaded);
      showTilesets(viewer, [...loaded.values()]);
    });
  }, [viewer, layers, addTilesets]);

  useEffect(() => {
    for (const [name, tileset] of tilesets) {
      if (!tileset.isDestroyed()) tileset.show = !hiddenLayers.has(name);
    }
  }, [tilesets, hiddenLayers]);

  return null;
};

export default LayerTilesets;
