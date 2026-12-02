import LayerTilesets from "@/components/LayerTilesets";
import MapView from "@/components/MapView";
import UploadPanel from "@/components/UploadPanel";
import useMapStore from "@/store";

/** The globe with every layer on it and the upload panel on top. */
const HomePage = () => {
  const hasViewer = useMapStore((s) => s.viewer !== undefined);

  return (
    <>
      <MapView />
      <LayerTilesets />
      {hasViewer && <UploadPanel />}
    </>
  );
};

export default HomePage;
