import type { Viewer } from "cesium";
import { create } from "zustand";

interface MapStore {
  /** The Cesium viewer, once the map has been created. */
  viewer?: Viewer;
  setViewer: (viewer?: Viewer) => void;
}

/** Shares the map's Cesium viewer with the components that work on it. */
const useMapStore = create<MapStore>()((set) => ({
  viewer: undefined,
  setViewer: (viewer) => set(() => ({ viewer })),
}));

export default useMapStore;
