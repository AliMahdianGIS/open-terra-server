import type { Cesium3DTileset, Viewer } from "cesium";
import { create } from "zustand";

interface MapStore {
  /** The Cesium viewer, once the map has been created. */
  viewer?: Viewer;
  /** Sets the viewer and forgets the tilesets of the previous one. */
  setViewer: (viewer?: Viewer) => void;
  /** The tilesets on the viewer, by layer name. Layers still loading or that failed are absent. */
  tilesets: ReadonlyMap<string, Cesium3DTileset>;
  addTilesets: (tilesets: ReadonlyMap<string, Cesium3DTileset>) => void;
  /** Names of the layers the user has turned off. Every other layer is shown. */
  hiddenLayers: ReadonlySet<string>;
  setLayerVisible: (name: string, visible: boolean) => void;
}

/** Shares the map's Cesium viewer, its tilesets and layer visibility with the components. */
const useMapStore = create<MapStore>()((set) => ({
  viewer: undefined,
  setViewer: (viewer) => set(() => ({ viewer, tilesets: new Map() })),
  tilesets: new Map(),
  addTilesets: (tilesets) =>
    set((state) => ({ tilesets: new Map([...state.tilesets, ...tilesets]) })),
  hiddenLayers: new Set(),
  setLayerVisible: (name, visible) =>
    set((state) => {
      const hiddenLayers = new Set(state.hiddenLayers);
      if (visible) hiddenLayers.delete(name);
      else hiddenLayers.add(name);
      return { hiddenLayers };
    }),
}));

export default useMapStore;
