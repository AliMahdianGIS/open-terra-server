import { cn } from "cn";
import { Scan } from "lucide-react";

import JobItem from "@/components/layers/JobItem";
import TileGlyph from "@/components/layers/TileGlyph";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import useJobs from "@/hooks/jobs/useJobs";
import useLayers from "@/hooks/layers/useLayers";
import { flyToTilesets } from "@/services/tilesets";
import useMapStore from "@/store";

/**
 * The map's legend: every layer, with a checkbox to show or hide it and a button to
 * zoom to it. Layers still converting, or that failed, are listed first.
 */
const LayersPanel = () => {
  const { data: layers, error, isPending } = useLayers();
  const jobs = useJobs().data ?? [];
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
    <section
      aria-labelledby="layers-heading"
      className="flex min-h-0 flex-1 flex-col"
    >
      <div className="flex items-center justify-between px-5 pt-5 pb-2">
        <h2
          id="layers-heading"
          className="text-sm font-semibold"
        >
          Layers
        </h2>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {jobs.length > 0 && (
          <ul className="flex flex-col" aria-label="Conversions">
            {jobs.map((job) => (
              <JobItem key={job.id} job={job} />
            ))}
          </ul>
        )}
        {isPending ? (
          <div role="status" aria-label="Loading layers">
            {[60, 45, 70].map((width) => (
              <div key={width} className="flex items-center gap-3 py-2.5 pr-2 pl-3">
                <Skeleton className="size-4.5 rounded-[5px]" />
                <span className="flex flex-1 flex-col gap-1.5">
                  <Skeleton className="h-3.5" style={{ width: `${width}%` }} />
                  <Skeleton className="h-2.5 w-16" />
                </span>
              </div>
            ))}
          </div>
        ) : error ? (
          <p className="px-3 py-2 text-sm text-destructive">
            Could not load the layers. Check that the server is running, then
            reload the page.
          </p>
        ) : layers.length === 0 ? (
          jobs.length === 0 && (
            <p className="flex items-start gap-3 px-3 py-2.5 text-sm text-pretty text-muted-foreground">
              <TileGlyph state="hidden" className="mt-px" />
              No layers yet. Add a zip of OBJ or 3DM files to publish your first one.
            </p>
          )
        ) : (
          <ul className="flex flex-col">
            {layers.map((layer) => {
              const visible = !hiddenLayers.has(layer.name);
              return (
                <li
                  key={layer.name}
                  className="group flex items-center rounded-lg hover:bg-accent/70"
                >
                  <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 py-2.5 pr-2 pl-3">
                    <Checkbox
                      checked={visible}
                      onCheckedChange={(checked) =>
                        setLayerVisible(layer.name, checked === true)
                      }
                      className="size-[18px] rounded-[5px] border-muted-foreground/50 bg-card shadow-xs"
                    />
                    <span className="flex min-w-0 flex-col">
                      <span
                        className={cn(
                          "truncate text-sm",
                          visible ? "font-medium" : "text-muted-foreground",
                        )}
                        title={layer.title}
                      >
                        {layer.title}
                      </span>
                      {layer.epsg_code !== null && (
                        <span className="text-xs text-muted-foreground tabular-nums">
                          EPSG:{layer.epsg_code}
                        </span>
                      )}
                    </span>
                  </label>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon-sm"
                    className="mr-1 text-muted-foreground hover:text-foreground"
                    aria-label={`Zoom to ${layer.title}`}
                    title="Zoom to layer"
                    disabled={!tilesets.has(layer.name)}
                    onClick={() => zoomTo(layer.name)}
                  >
                    <Scan />
                  </Button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
};

export default LayersPanel;
