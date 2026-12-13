import { Credit, ImageryLayer, OpenStreetMapImageryProvider, UrlTemplateImageryProvider } from "cesium";

const link = (href: string, text: string) =>
  `<a href="${href}" target="_blank" rel="noopener noreferrer">${text}</a>`;
const OSM_CREDIT = `© ${link("https://www.openstreetmap.org/copyright", "OpenStreetMap contributors")}`;
const ESRI_URL = "https://server.arcgisonline.com/ArcGIS/rest/services";

const esri = (service: string, credit: string, maximumLevel = 16) =>
  new ImageryLayer(
    new UrlTemplateImageryProvider({
      url: `${ESRI_URL}/${service}/MapServer/tile/{z}/{y}/{x}`,
      maximumLevel,
      credit: new Credit(credit, true),
    }),
  );
const ESRI_CANVAS_CREDIT =
  "Esri, HERE, Garmin, © OpenStreetMap contributors, and the GIS user community";

export interface BaseMap {
  name: string;
  /** One small tile of the same region for every map, so the previews compare. */
  thumbnail: string;
  /** Only offered when a Cesium Ion token is configured. */
  ion?: boolean;
  create: () => ImageryLayer;
}

/** The base maps the user can pick, by id. All but `ion` work without any key. */
export const BASE_MAPS: Record<string, BaseMap> = {
  ion: {
    name: "Cesium imagery",
    // Cesium's bundled Natural Earth tiles: the eastern hemisphere at level 0.
    thumbnail: `${CESIUM_BASE_URL}/Assets/Textures/NaturalEarthII/0/1/0.jpg`,
    ion: true,
    create: () => ImageryLayer.fromWorldImagery({}),
  },
  satellite: {
    name: "Satellite",
    thumbnail: `${ESRI_URL}/World_Imagery/MapServer/tile/2/1/2`,
    create: () =>
      esri(
        "World_Imagery",
        "Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community",
        19,
      ),
  },
  osm: {
    name: "Streets",
    thumbnail: "https://tile.openstreetmap.org/2/2/1.png",
    create: () =>
      new ImageryLayer(
        new OpenStreetMapImageryProvider({
          url: "https://tile.openstreetmap.org/",
          // Cesium's default credit is outdated (MapQuest, CC-BY-SA); OSM asks for this one.
          credit: new Credit(OSM_CREDIT, true),
        }),
      ),
  },
  light: {
    name: "Light",
    thumbnail: `${ESRI_URL}/Canvas/World_Light_Gray_Base/MapServer/tile/2/1/2`,
    create: () => esri("Canvas/World_Light_Gray_Base", ESRI_CANVAS_CREDIT),
  },
  dark: {
    name: "Dark",
    thumbnail: `${ESRI_URL}/Canvas/World_Dark_Gray_Base/MapServer/tile/2/1/2`,
    create: () => esri("Canvas/World_Dark_Gray_Base", ESRI_CANVAS_CREDIT),
  },
};
