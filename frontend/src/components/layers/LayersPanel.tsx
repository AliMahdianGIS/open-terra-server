import { LocateFixed } from "lucide-react";

import JobItem from "@/components/layers/JobItem";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import useJobs from "@/hooks/jobs/useJobs";
import useLayers from "@/hooks/layers/useLayers";
import { flyToTilesets } from "@/services/tilesets";
import useMapStore from "@/store";

/**
 * The map's legend: every layer, with a swatch to show or hide it (filled when shown)
 * and a button to zoom to it. Layers still converting, or that failed, are listed first.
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
      <div className="flex items-baseline justify-between px-5 pt-5 pb-2">
        <h2
          id="layers-heading"
          className="text-sm font-semibold font-stretch-112%"
        >
          Layers
        </h2>
        {layers && layers.length > 0 && (
          <span className="text-xs text-muted-foreground tabular-nums">
            {layers.length}
          </span>
        )}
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
          <p className="px-3 py-2 text-sm text-muted-foreground">
            Loading layers…
          </p>
        ) : error ? (
          <p className="px-3 py-2 text-sm text-destructive">
            Could not load the layers. Check that the server is running, then
            reload the page.
          </p>
        ) : layers.length === 0 ? (
          jobs.length === 0 && (
            <p className="px-3 py-2 text-sm text-pretty text-muted-foreground">
              No layers yet. Add a zip of OBJ files to publish your first one.
            </p>
          )
        ) : (
          <ul className="flex flex-col">
            {layers.map((layer) => {
              const visible = !hiddenLayers.has(layer.name);
              return (
                <li
                  key={layer.name}
                  className="group flex items-center gap-1 rounded-md hover:bg-accent"
                >
                  <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 py-2 pl-3">
                    <Checkbox
                      checked={visible}
                      onCheckedChange={(checked) =>
                        setLayerVisible(layer.name, checked === true)
                      }
                      className="size-3.5 rounded-[3px] border-primary/70 dark:bg-transparent [&_svg]:hidden"
                    />
                    <span className="flex min-w-0 flex-col">
                      <span
                        className={
                          visible
                            ? "truncate text-sm"
                            : "truncate text-sm text-muted-foreground"
                        }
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
                    <LocateFixed />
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
