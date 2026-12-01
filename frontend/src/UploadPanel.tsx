import { type FormEvent, useEffect, useRef, useState } from "react";

import { type LayerCreated, uploadLayer } from "./api";

type Phase =
  | { kind: "idle" }
  | { kind: "uploading"; fraction: number }
  | { kind: "converting"; since: number }
  | { kind: "done"; layer: LayerCreated }
  | { kind: "error"; message: string };

interface Props {
  /** Called with the new layer once the server has converted it. */
  onPublished: (layer: LayerCreated) => void;
}

/** A floating panel to upload a zip of OBJ files and publish it as a layer. */
export function UploadPanel({ onPublished }: Props) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [crs, setCrs] = useState("");
  const [upAxis, setUpAxis] = useState<"z" | "y">("z");
  const [axisOrder, setAxisOrder] = useState<"auto" | "xy" | "crs">("auto");
  const [heightOffset, setHeightOffset] = useState("0");
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });
  const abortRef = useRef<AbortController | null>(null);
  const now = useNow(phase.kind === "converting");

  useEffect(() => () => abortRef.current?.abort(), []);

  const busy = phase.kind === "uploading" || phase.kind === "converting";

  function pickFile(picked: File | null) {
    setFile(picked);
    if (picked && !title) setTitle(picked.name.replace(/\.zip$/i, ""));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || !title.trim()) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setPhase({ kind: "uploading", fraction: 0 });
    try {
      const layer = await uploadLayer(
        {
          file,
          title: title.trim(),
          crs: crs.trim() || undefined,
          up_axis: upAxis,
          axis_order: axisOrder,
          height_offset: Number(heightOffset) || 0,
        },
        (fraction) =>
          setPhase(
            fraction < 1
              ? { kind: "uploading", fraction }
              : { kind: "converting", since: Date.now() },
          ),
        controller.signal,
      );
      setPhase({ kind: "done", layer });
      setFile(null);
      setTitle("");
      onPublished(layer);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        setPhase({ kind: "idle" });
      } else {
        setPhase({ kind: "error", message: (error as Error).message });
      }
    } finally {
      abortRef.current = null;
    }
  }

  if (!open) {
    return (
      <button type="button" className="panel-toggle" onClick={() => setOpen(true)}>
        + Add layer
      </button>
    );
  }

  return (
    <form className="panel" onSubmit={submit}>
      <header className="panel-header">
        <h2>Add layer</h2>
        <button
          type="button"
          className="icon-button"
          aria-label="Close"
          onClick={() => setOpen(false)}
          disabled={busy}
        >
          ×
        </button>
      </header>

      <label className="field">
        <span>Zip of OBJ files</span>
        <input
          type="file"
          accept=".zip,application/zip"
          disabled={busy}
          onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
          key={phase.kind === "done" ? "reset" : "file"}
        />
        <small>Include the .mtl files, textures and a .prj file if you have one.</small>
      </label>

      <label className="field">
        <span>Title</span>
        <input
          type="text"
          value={title}
          maxLength={255}
          required
          disabled={busy}
          onChange={(e) => setTitle(e.target.value)}
        />
      </label>

      <label className="field">
        <span>Coordinate system</span>
        <input
          type="text"
          value={crs}
          placeholder="From the .prj file"
          disabled={busy}
          onChange={(e) => setCrs(e.target.value)}
        />
        <small>EPSG code or WKT. Needed when the zip has no .prj file.</small>
      </label>

      <details className="advanced">
        <summary>Advanced</summary>
        <label className="field">
          <span>Height axis</span>
          <select
            value={upAxis}
            disabled={busy}
            onChange={(e) => setUpAxis(e.target.value as "z" | "y")}
          >
            <option value="z">Z (most GIS exports)</option>
            <option value="y">Y (most 3D modelling tools)</option>
          </select>
        </label>
        <label className="field">
          <span>Axis order</span>
          <select
            value={axisOrder}
            disabled={busy}
            onChange={(e) => setAxisOrder(e.target.value as "auto" | "xy" | "crs")}
          >
            <option value="auto">Automatic</option>
            <option value="xy">Easting / longitude first</option>
            <option value="crs">As the CRS defines</option>
          </select>
        </label>
        <label className="field">
          <span>Height offset (m)</span>
          <input
            type="number"
            step="any"
            value={heightOffset}
            disabled={busy}
            onChange={(e) => setHeightOffset(e.target.value)}
          />
        </label>
      </details>

      <Status phase={phase} now={now} />

      <div className="actions">
        {/* Only the upload can be cancelled: the server finishes a conversion once started. */}
        {phase.kind === "uploading" ? (
          <button type="button" onClick={() => abortRef.current?.abort()}>
            Cancel
          </button>
        ) : phase.kind === "converting" ? null : (
          <button type="submit" className="primary" disabled={!file || !title.trim()}>
            Upload and convert
          </button>
        )}
      </div>
    </form>
  );
}

function Status({ phase, now }: { phase: Phase; now: number }) {
  switch (phase.kind) {
    case "uploading":
      return (
        <div className="status">
          <progress value={phase.fraction} />
          Uploading… {Math.round(phase.fraction * 100)}%
        </div>
      );
    case "converting":
      return (
        <div className="status">
          <progress />
          Converting to 3D Tiles… {formatElapsed(now - phase.since)}
          <small>Large datasets can take many minutes. Keep this page open.</small>
        </div>
      );
    case "done":
      return (
        <div className="status success">
          Added “{phase.layer.title}”.
          {phase.layer.warnings.length > 0 && (
            <ul className="warnings">
              {phase.layer.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
        </div>
      );
    case "error":
      return (
        <div className="status error" role="alert">
          {phase.message}
        </div>
      );
    default:
      return null;
  }
}

/** The current time, updated every second while `active`. */
function useNow(active: boolean): number {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!active) return;
    setNow(Date.now());
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [active]);
  return now;
}

function formatElapsed(ms: number): string {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
