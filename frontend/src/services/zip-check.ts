import { BlobReader, type FileEntry, TextWriter, ZipReader, configure } from "@zip.js/zip.js";

// The few small entries read here don't need workers; it also keeps Vite's bundling simple.
configure({ useWebWorkers: false });

export interface ZipCheck {
  objCount: number;
  rhinoCount: number;
  mtlCount: number;
  textureCount: number;
  /** The CRS name in the first .prj file, or null when there is none. */
  prjCrs: string | null;
  /** Problems that stop the conversion. */
  errors: string[];
  /** Problems the conversion survives, such as untextured parts. */
  warnings: string[];
}

const TEXTURE = /\.(png|jpe?g|tiff?|bmp|tga|gif|webp|dds|ktx2?)$/i;
const TEXTURE_KEYS = /^(map_\w+|bump|disp|decal|refl|norm)\s+/i;
const OBJ_HEAD_BYTES = 64 * 1024;

/**
 * Reads a zip's file list (stored at its end, so a multi-GB file isn't loaded) and the small
 * text entries it needs, to catch problems before the upload. Mirrors what the server expects.
 */
export const checkZip = async (file: File): Promise<ZipCheck> => {
  const reader = new ZipReader(new BlobReader(file));
  try {
    const files = (await reader.getEntries()).filter((e): e is FileEntry => !e.directory);
    const byPath = new Map(files.map((e) => [normalize(e.filename), e]));
    const ofType = (ext: string) => files.filter((e) => e.filename.toLowerCase().endsWith(ext));
    const objs = ofType(".obj");
    const rhinos = ofType(".3dm");
    const mtls = ofType(".mtl");
    const prjs = ofType(".prj");
    const missingMtl = new Set<string>();
    const missingTextures = new Set<string>();

    for (const obj of objs) {
      for (const line of (await readHead(obj)).split(/\r?\n/)) {
        const match = /^mtllib\s+(.+)$/.exec(line.trim());
        if (!match) continue;
        const rest = match[1].trim();
        // Like the server: a name with spaces wins when it exists, else split on spaces.
        const names = byPath.has(resolve(obj.filename, rest)) ? [rest] : rest.split(/\s+/);
        for (const name of names) {
          if (!byPath.has(resolve(obj.filename, name))) missingMtl.add(name);
        }
      }
    }
    for (const mtl of mtls) {
      for (const line of (await mtl.getData(new TextWriter())).split(/\r?\n/)) {
        const trimmed = line.trim();
        if (!TEXTURE_KEYS.test(trimmed)) continue;
        const rest = trimmed.replace(TEXTURE_KEYS, "");
        // Options such as "-s 1 1 1" come first; the file name is then the last word.
        const name = rest.startsWith("-") ? rest.split(/\s+/).pop()! : rest;
        if (!byPath.has(resolve(mtl.filename, name))) missingTextures.add(name);
      }
    }

    const prjCrs = prjs.length ? crsName(await prjs[0].getData(new TextWriter())) : null;
    const errors: string[] = [];
    const warnings: string[] = [];
    if (!objs.length && !rhinos.length) errors.push("The zip has no .obj or .3dm files.");
    if (missingMtl.size) warnings.push(`Missing material files: ${list(missingMtl)}`);
    if (missingTextures.size) warnings.push(`Missing textures: ${list(missingTextures)}`);
    return {
      objCount: objs.length,
      rhinoCount: rhinos.length,
      mtlCount: mtls.length,
      textureCount: files.filter((e) => TEXTURE.test(e.filename)).length,
      prjCrs,
      errors,
      warnings,
    };
  } finally {
    await reader.close();
  }
};

/** The start of an entry as text, without inflating the rest (mtllib sits in the header). */
// shortcut: an mtllib line after the first 64 KB is not seen; read the whole OBJ if exporters do that.
const readHead = async (entry: FileEntry): Promise<string> => {
  const decoder = new TextDecoder();
  let text = "";
  let size = 0;
  const controller = new AbortController();
  const sink = new WritableStream<Uint8Array>({
    write(chunk) {
      text += decoder.decode(chunk, { stream: true });
      size += chunk.length;
      if (size >= OBJ_HEAD_BYTES) controller.abort();
    },
  });
  try {
    await entry.getData(sink, { signal: controller.signal });
  } catch (error) {
    if (!controller.signal.aborted) throw error;
  }
  return text;
};

/** The name a WKT (OGC, ESRI, WKT2) or PROJJSON text gives its CRS. */
const crsName = (text: string): string => {
  try {
    const name = (JSON.parse(text) as { name?: unknown }).name;
    if (typeof name === "string") return name;
  } catch {
    // Not JSON: WKT.
  }
  return /^\s*\w+\s*\[\s*"([^"]*)"/.exec(text)?.[1] || "unnamed CRS";
};

const normalize = (path: string): string => {
  const parts: string[] = [];
  for (const part of path.replace(/\\/g, "/").split("/")) {
    if (part === "..") parts.pop();
    else if (part && part !== ".") parts.push(part);
  }
  return parts.join("/").toLowerCase();
};

/** A path written inside `from` (relative to its folder, or absolute) as a zip path. */
const resolve = (from: string, path: string): string => {
  const dir = from.replace(/\\/g, "/").split("/").slice(0, -1).join("/");
  return normalize(`${dir}/${path}`);
};

const list = (names: Set<string>): string => {
  const all = [...names];
  return all.length > 5 ? `${all.slice(0, 5).join(", ")} and ${all.length - 5} more` : all.join(", ");
};
