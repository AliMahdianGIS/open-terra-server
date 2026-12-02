import { Layers, LocateFixed } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import useLayers from "@/hooks/useLayers";
import { flyToTilesets } from "@/services/tilesets";
import useMapStore from "@/store";

/**
 * A floating panel that lists the layers, each with a checkbox to show or hide it
 * and a button to zoom to it.
 */
const LayersPanel = () => {
  const { data: layers, error, isPending } = useLayers();
  const hiddenLayers = useMapStore((s) => s.hiddenLayers);
  const setLayerVisible = useMapStore((s) => s.setLayerVisible);
  const viewer = useMapStore((s) => s.viewer);
  const tilesets = useMapStore((s) => s.tilesets);

  /** Zooming to a hidden layer turns it on, so there is something to see. */
  const zoomTo = (name: string) => {
    const tileset = tilesets.get(name);
    if (!viewer || !tileset) return;
    setLayerVisible(name, true);
    flyToTilesets(viewer, [tileset]);
  };

  return (
    <Card size="sm" className="min-h-0 overflow-y-auto bg-card/95 shadow-xl backdrop-blur">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Layers className="size-4" />
          Layers
        </CardTitle>
      </CardHeader>
      <CardContent>
        {isPending ? (
          <p className="text-muted-foreground">Loading…</p>
        ) : error ? (
          <p className="text-destructive">Could not load the layers.</p>
        ) : layers.length === 0 ? (
          <p className="text-muted-foreground">No layers yet.</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {layers.map((layer) => (
              <li key={layer.name} className="flex items-center gap-1">
                <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 hover:bg-accent">
                  <Checkbox
                    checked={!hiddenLayers.has(layer.name)}
                    onCheckedChange={(checked) => setLayerVisible(layer.name, checked === true)}
                  />
                  <span className="truncate" title={layer.title}>
                    {layer.title}
                  </span>
                </label>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Zoom to ${layer.title}`}
                  title="Zoom to layer"
                  disabled={!tilesets.has(layer.name)}
                  onClick={() => zoomTo(layer.name)}
                >
                  <LocateFixed />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
};

export default LayersPanel;
