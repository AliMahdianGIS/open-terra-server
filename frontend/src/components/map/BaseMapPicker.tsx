import { useState } from "react";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import useMapConfig from "@/hooks/map/useMapConfig";
import { BASE_MAPS, type BaseMap } from "@/services/basemaps";
import useMapStore from "@/store";

/** A tile of the map with its name, as in the trigger and each choice. */
const Preview = ({ map, className = "" }: { map: BaseMap; className?: string }) => (
  <span className={`relative block size-16 overflow-hidden rounded-md ${className}`}>
    <img src={map.thumbnail} alt="" className="size-full scale-125 object-cover" />
    <span className="absolute inset-x-0 bottom-0 bg-linear-to-t from-black/80 to-transparent px-1.5 pt-3 pb-1 text-left text-[11px] leading-tight font-medium text-white">
      {map.name}
    </span>
  </span>
);

/**
 * The map's base imagery: a preview of the current one that opens previews of all of them.
 * MapView starts with Cesium imagery when an Ion token is set, otherwise OpenStreetMap.
 */
const BaseMapPicker = () => {
  const viewer = useMapStore((s) => s.viewer);
  const { data: config } = useMapConfig();
  const hasIon = Boolean(config?.cesium_ion_token);
  const [choice, setChoice] = useState<string>();
  const [open, setOpen] = useState(false);

  if (!viewer) return null;
  const current = choice ?? (hasIon ? "ion" : "osm");
  const maps = Object.entries(BASE_MAPS).filter(([, map]) => hasIon || !map.ion);

  const change = (id: string) => {
    setOpen(false);
    if (id === current) return;
    const layers = viewer.imageryLayers;
    layers.remove(layers.get(0));
    layers.add(BASE_MAPS[id].create(), 0);
    setChoice(id);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        aria-label={`Base map: ${BASE_MAPS[current].name}. Change`}
        className="rounded-md shadow-xl shadow-black/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      >
        <Preview map={BASE_MAPS[current]} />
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        sideOffset={8}
        className="w-auto bg-popover/95 p-3 ring-0 shadow-2xl shadow-black/40 backdrop-blur-md"
      >
        <h2 className="text-sm font-semibold font-stretch-112%">Base map</h2>
        <div className="grid grid-cols-3 gap-2 sm:grid-flow-col sm:grid-cols-none">
          {maps.map(([id, map]) => (
            <button
              key={id}
              type="button"
              aria-pressed={id === current}
              onClick={() => change(id)}
              className="group rounded-lg p-0.5 ring-1 ring-transparent transition hover:ring-white/30 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none aria-pressed:ring-2 aria-pressed:ring-primary"
            >
              <Preview map={map} />
            </button>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
};

export default BaseMapPicker;
