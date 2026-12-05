import { ChevronDown, X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";

import FileDrop from "@/components/FileDrop";
import FormField from "@/components/FormField";
import UploadStatus, { type UploadPhase } from "@/components/UploadStatus";
import ZipSummary from "@/components/ZipSummary";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import useAddLayer from "@/hooks/useAddLayer";
import useCrsInfo from "@/hooks/useCrsInfo";
import useZipCheck from "@/hooks/useZipCheck";
import { isCancel } from "@/services/api-client";

interface Props {
  onClose: () => void;
}

/** A floating panel to upload a zip of OBJ files and publish it as a layer. */
const UploadPanel = ({ onClose }: Props) => {
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [crs, setCrs] = useState("");
  const [upAxis, setUpAxis] = useState<"z" | "y">("z");
  const [axisOrder, setAxisOrder] = useState<"auto" | "xy" | "crs">("auto");
  const [heightOffset, setHeightOffset] = useState("0");
  const [fraction, setFraction] = useState(0);
  const [convertingSince, setConvertingSince] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const addLayer = useAddLayer();
  const zipCheck = useZipCheck(file);
  const crsInfo = useCrsInfo(crs);
  const zipErrors = zipCheck.data?.errors ?? [];
  const zipWarnings =
    zipCheck.data && !zipCheck.data.prjCrs && !crs.trim()
      ? ["No .prj file in the zip: enter the coordinate system below."]
      : [];
  // Block only on what will certainly fail (the CRS warning goes once a CRS is entered); a
  // check still running or a read error the server may cope with doesn't stop the upload.
  const blocked = zipErrors.length > 0 || zipWarnings.length > 0;

  useEffect(() => () => abortRef.current?.abort(), []);

  const phase: UploadPhase = addLayer.isPending
    ? convertingSince === null
      ? { kind: "uploading", fraction }
      : { kind: "converting", since: convertingSince }
    : addLayer.isSuccess
      ? { kind: "done", layer: addLayer.data }
      : addLayer.isError
        ? { kind: "error", message: addLayer.error.message }
        : { kind: "idle" };
  const busy = addLayer.isPending;

  const pickFile = (picked: File | null) => {
    setFile(picked);
    if (picked && !title) setTitle(picked.name.replace(/\.zip$/i, ""));
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!file || !title.trim() || blocked) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setFraction(0);
    setConvertingSince(null);
    addLayer.mutate(
      {
        upload: {
          file,
          title: title.trim(),
          crs: crs.trim() || undefined,
          up_axis: upAxis,
          axis_order: axisOrder,
          height_offset: Number(heightOffset) || 0,
        },
        onUploadProgress: (f) => {
          setFraction(f);
          if (f >= 1) setConvertingSince((since) => since ?? Date.now());
        },
        signal: controller.signal,
      },
      {
        onSuccess: () => {
          setFile(null);
          setTitle("");
        },
        onError: (error) => {
          if (isCancel(error)) addLayer.reset();
        },
        onSettled: () => {
          abortRef.current = null;
        },
      },
    );
  };

  return (
    <Card className="max-h-full min-h-0 overflow-y-auto bg-popover/95 shadow-2xl shadow-black/40 ring-border backdrop-blur-md duration-200 animate-in fade-in-0 slide-in-from-left-2 motion-reduce:animate-none">
      <form onSubmit={submit} className="contents">
        <CardHeader>
          <CardTitle className="font-semibold font-stretch-112%">Add layer</CardTitle>
          <CardAction>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Close"
              onClick={onClose}
              disabled={busy}
            >
              <X />
            </Button>
          </CardAction>
        </CardHeader>

        <CardContent className="flex flex-col gap-4">
          <FormField
            label="Zip of OBJ files"
            hint="Include the .mtl files, textures and a .prj file if you have one."
          >
            {(id) => (
              <FileDrop
                id={id}
                file={file}
                accept=".zip,application/zip"
                disabled={busy}
                onChange={pickFile}
                key={phase.kind === "done" ? "reset" : "file"}
              />
            )}
          </FormField>

          {file && !busy && (
            <ZipSummary
              check={zipCheck.data}
              readError={zipCheck.error?.message ?? null}
              errors={zipErrors}
              warnings={zipWarnings}
            />
          )}

          <FormField label="Title">
            {(id) => (
              <Input
                id={id}
                type="text"
                value={title}
                maxLength={255}
                required
                disabled={busy}
                onChange={(e) => setTitle(e.target.value)}
              />
            )}
          </FormField>

          <FormField
            label="Coordinate system"
            hint="EPSG code or WKT. Needed when the zip has no .prj file."
          >
            {(id) => (
              <Input
                id={id}
                type="text"
                value={crs}
                placeholder="From the .prj file"
                disabled={busy}
                onChange={(e) => setCrs(e.target.value)}
              />
            )}
          </FormField>
          {crs.trim() && (crsInfo.data || crsInfo.error) && (
            <p
              aria-live="polite"
              className={`-mt-2 text-xs ${crsInfo.data?.known ? "text-muted-foreground" : "text-destructive"}`}
              title={crsInfo.data?.area_of_use ?? undefined}
            >
              {!crsInfo.data
                ? crsInfo.error?.message
                : crsInfo.data.known
                  ? `${crsInfo.data.name} · ${crsInfo.data.units.join(", ")}`
                  : "Unknown CRS"}
            </p>
          )}

          <Collapsible className="flex flex-col gap-4">
            <CollapsibleTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="group -mx-2 self-start text-muted-foreground"
              >
                Advanced
                <ChevronDown className="transition-transform group-data-[state=open]:rotate-180" />
              </Button>
            </CollapsibleTrigger>
            <CollapsibleContent className="flex flex-col gap-4">
              <FormField label="Height axis">
                {(id) => (
                  <Select
                    value={upAxis}
                    disabled={busy}
                    onValueChange={(value) => setUpAxis(value as "z" | "y")}
                  >
                    <SelectTrigger id={id} className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="z">Z (most GIS exports)</SelectItem>
                      <SelectItem value="y">Y (most 3D modelling tools)</SelectItem>
                    </SelectContent>
                  </Select>
                )}
              </FormField>
              <FormField label="Axis order">
                {(id) => (
                  <Select
                    value={axisOrder}
                    disabled={busy}
                    onValueChange={(value) => setAxisOrder(value as "auto" | "xy" | "crs")}
                  >
                    <SelectTrigger id={id} className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="auto">Automatic</SelectItem>
                      <SelectItem value="xy">Easting / longitude first</SelectItem>
                      <SelectItem value="crs">As the CRS defines</SelectItem>
                    </SelectContent>
                  </Select>
                )}
              </FormField>
              <FormField label="Height offset (m)">
                {(id) => (
                  <Input
                    id={id}
                    type="number"
                    step="any"
                    value={heightOffset}
                    disabled={busy}
                    onChange={(e) => setHeightOffset(e.target.value)}
                  />
                )}
              </FormField>
            </CollapsibleContent>
          </Collapsible>

          <UploadStatus phase={phase} />
        </CardContent>

        <CardFooter className="justify-end bg-transparent">
          {/* Only the upload can be cancelled: the server finishes a conversion once started. */}
          {phase.kind === "uploading" ? (
            <Button type="button" variant="outline" onClick={() => abortRef.current?.abort()}>
              Cancel
            </Button>
          ) : phase.kind === "converting" ? null : (
            <Button type="submit" disabled={!file || !title.trim() || blocked}>
              Upload and convert
            </Button>
          )}
        </CardFooter>
      </form>
    </Card>
  );
};

export default UploadPanel;
