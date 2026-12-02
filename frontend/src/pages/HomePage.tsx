import LayersPanel from "@/components/LayersPanel";
import LayerTilesets from "@/components/LayerTilesets";
import MapView from "@/components/MapView";
import UploadPanel from "@/components/UploadPanel";
import useMapStore from "@/store";

/** The globe with every layer on it, and the layers and upload panels down its left side. */
const HomePage = () => {
  const hasViewer = useMapStore((s) => s.viewer !== undefined);

  return (
    <>
      <MapView />
      <LayerTilesets />
      {hasViewer && (
        <div className="pointer-events-none absolute top-4 bottom-4 left-4 z-10 flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-3 *:pointer-events-auto">
          <LayersPanel />
          <UploadPanel />
        </div>
      )}
    </>
  );
};

export default HomePage;
