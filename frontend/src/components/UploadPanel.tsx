import { ChevronDown, Plus, X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";

import FormField from "@/components/FormField";
import UploadStatus, { type UploadPhase } from "@/components/UploadStatus";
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
import { isCancel } from "@/services/api-client";

/** A floating panel to upload a zip of OBJ files and publish it as a layer. */
const UploadPanel = () => {
  const [open, setOpen] = useState(false);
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
    if (!file || !title.trim()) return;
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

  if (!open) {
    return (
      <Button
        type="button"
        variant="secondary"
        className="absolute top-4 left-4 z-10 shadow-lg"
        onClick={() => setOpen(true)}
      >
        <Plus />
        Add layer
      </Button>
    );
  }

  return (
    <Card className="absolute top-4 left-4 z-10 max-h-[calc(100dvh-2rem)] w-[min(22rem,calc(100vw-2rem))] overflow-y-auto bg-card/95 shadow-xl backdrop-blur">
      <form onSubmit={submit} className="contents">
        <CardHeader>
          <CardTitle>Add layer</CardTitle>
          <CardAction>
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label="Close"
              onClick={() => setOpen(false)}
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
              <Input
                id={id}
                type="file"
                accept=".zip,application/zip"
                disabled={busy}
                onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
                key={phase.kind === "done" ? "reset" : "file"}
              />
            )}
          </FormField>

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

        <CardFooter className="justify-end">
          {/* Only the upload can be cancelled: the server finishes a conversion once started. */}
          {phase.kind === "uploading" ? (
            <Button type="button" variant="outline" onClick={() => abortRef.current?.abort()}>
              Cancel
            </Button>
          ) : phase.kind === "converting" ? null : (
            <Button type="submit" disabled={!file || !title.trim()}>
              Upload and convert
            </Button>
          )}
        </CardFooter>
      </form>
    </Card>
  );
};

export default UploadPanel;
