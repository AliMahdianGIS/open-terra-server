import { useState } from "react";

import BaseMapPicker from "@/components/map/BaseMapPicker";
import LayerTilesets from "@/components/map/LayerTilesets";
import MapView from "@/components/map/MapView";
import ZoomButtons from "@/components/map/ZoomButtons";
import Sidebar from "@/components/layout/Sidebar";
import UploadPanel from "@/components/upload/UploadPanel";

/**
 * The layer sidebar docked beside the globe (below it on small screens), with the
 * add-layer panel floating over the map's top-left corner while it is open.
 */
const HomePage = () => {
  const [adding, setAdding] = useState(false);
  // A new key gives "Add another" a fresh, empty panel.
  const [panelKey, setPanelKey] = useState(0);

  return (
    <div className="flex h-full flex-col md:flex-row">
      <Sidebar adding={adding} onAddLayer={() => setAdding(true)} />
      <div className="relative order-first min-h-0 flex-1 md:order-none">
        <MapView />
        <LayerTilesets />
        {/* Above the map's credits, which sit along the bottom edge. */}
        <div className="absolute bottom-10 left-3 z-10 flex flex-col gap-2">
          <ZoomButtons />
          <BaseMapPicker />
        </div>
        {adding && (
          // Stops short of the bottom so the map's credits stay visible.
          <div className="pointer-events-none absolute top-3 bottom-10 left-3 z-10 flex w-[min(22rem,calc(100%-1.5rem))] flex-col *:pointer-events-auto">
            <UploadPanel
              key={panelKey}
              onClose={() => setAdding(false)}
              onAddAnother={() => setPanelKey((k) => k + 1)}
            />
          </div>
        )}
      </div>
    </div>
  );
};

export default HomePage;
