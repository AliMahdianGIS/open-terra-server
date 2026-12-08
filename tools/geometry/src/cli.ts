#!/usr/bin/env node
// otgeo: glTF processing for converted layers. Usage: otgeo normals <folder>
import { readdir } from "node:fs/promises";
import { join } from "node:path";
import { NodeIO } from "@gltf-transform/core";
import { normals, weld } from "@gltf-transform/functions";

const [command, folder] = process.argv.slice(2);
if (command !== "normals" || !folder) {
  console.error("Usage: otgeo normals <folder>");
  process.exit(2);
}

// Obj2Tiles writes no normals, so CesiumJS can't light the faces and walls and roofs blend
// together. Add flat (per-face) normals to every .glb below the folder, in place; primitives
// that already have normals keep them. Welding afterwards shares the identical vertices again.
const io = new NodeIO();
const files = (await readdir(folder, { recursive: true })).filter((f) =>
  f.toLowerCase().endsWith(".glb"),
);
for (const [i, file] of files.entries()) {
  const path = join(folder, file);
  const document = await io.read(path);
  await document.transform(normals(), weld());
  await io.write(path, document);
  console.log(`${i + 1}/${files.length} ${file}`);
}
