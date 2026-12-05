import { X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";

import FileStep from "@/components/FileStep";
import OptionsStep, { type LayerOptions } from "@/components/OptionsStep";
import PublishStep from "@/components/PublishStep";
import ReviewStep from "@/components/ReviewStep";
import StepBar from "@/components/StepBar";
import type { UploadPhase } from "@/components/UploadStatus";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import useAddLayer, { type UploadProgress } from "@/hooks/useAddLayer";
import useZipCheck from "@/hooks/useZipCheck";
import { isCancel } from "@/services/api-client";

const STEPS = ["File", "Review", "Options", "Publish"] as const;
const PUBLISH = STEPS.length - 1;

interface Props {
  onClose: () => void;
  /** Called from the success message to start over with an empty panel. */
  onAddAnother: () => void;
}

/** A floating panel that walks through uploading a zip of OBJ files as a new layer. */
const UploadPanel = ({ onClose, onAddAnother }: Props) => {
  const [step, setStep] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [options, setOptions] = useState<LayerOptions>({
    crs: "",
    upAxis: "z",
    axisOrder: "auto",
    heightOffset: "0",
  });
  const [progress, setProgress] = useState<UploadProgress>({ fraction: 0 });
  const [convertingSince, setConvertingSince] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const addLayer = useAddLayer();
  const zipCheck = useZipCheck(file);
  const zipErrors = zipCheck.data?.errors ?? [];
  const zipWarnings =
    zipCheck.data && !zipCheck.data.prjCrs && !options.crs.trim()
      ? ["No .prj file in the zip: enter the coordinate system under Options."]
      : [];
  // Each step blocks only on what will certainly fail: a check still running or a read
  // error the server may cope with doesn't stop the upload.
  const canLeave = [
    file !== null,
    title.trim() !== "" && zipErrors.length === 0,
    zipWarnings.length === 0,
  ];

  useEffect(() => () => abortRef.current?.abort(), []);

  const phase: UploadPhase = addLayer.isPending
    ? convertingSince === null
      ? { kind: "uploading", ...progress }
      : { kind: "converting", since: convertingSince }
    : addLayer.isSuccess
      ? { kind: "done", layer: addLayer.data }
      : addLayer.isError
        ? { kind: "error", message: addLayer.error.message }
        : { kind: "idle" };

  const pickFile = (picked: File | null) => {
    setFile(picked);
    if (picked && !title) setTitle(picked.name.replace(/\.zip$/i, ""));
  };

  const upload = () => {
    if (!file) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setProgress({ fraction: 0 });
    setConvertingSince(null);
    addLayer.mutate(
      {
        upload: {
          file,
          title: title.trim(),
          crs: options.crs.trim() || undefined,
          up_axis: options.upAxis,
          axis_order: options.axisOrder,
          height_offset: Number(options.heightOffset) || 0,
        },
        onUploadProgress: (p) => {
          setProgress(p);
          if (p.fraction >= 1) setConvertingSince((since) => since ?? Date.now());
        },
        signal: controller.signal,
      },
      {
        onError: (error) => {
          if (isCancel(error)) addLayer.reset();
        },
        onSettled: () => {
          abortRef.current = null;
        },
      },
    );
  };

  // Enter in a field moves on, like the footer's main button.
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (step < PUBLISH) {
      if (canLeave[step]) setStep(step + 1);
    } else if (phase.kind === "idle" || phase.kind === "error") {
      upload();
    }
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
              disabled={addLayer.isPending}
            >
              <X />
            </Button>
          </CardAction>
          <StepBar steps={STEPS} current={step} />
        </CardHeader>

        <CardContent className="flex flex-col gap-4">
          {step === 0 && <FileStep file={file} onChange={pickFile} />}
          {step === 1 && (
            <ReviewStep
              check={zipCheck.data}
              readError={zipCheck.error?.message ?? null}
              errors={zipErrors}
              warnings={zipWarnings}
              title={title}
              onTitleChange={setTitle}
            />
          )}
          {step === 2 && (
            <OptionsStep
              options={options}
              onChange={(change) => setOptions((o) => ({ ...o, ...change }))}
              prjCrs={zipCheck.data?.prjCrs}
            />
          )}
          {step === PUBLISH && (
            <PublishStep
              fileName={file?.name}
              title={title.trim()}
              crs={options.crs}
              prjCrs={zipCheck.data?.prjCrs}
              phase={phase}
            />
          )}
        </CardContent>

        <CardFooter className="justify-end gap-2 bg-transparent">
          {/* Only the upload can be cancelled: the server finishes a conversion once started. */}
          {phase.kind === "uploading" ? (
            <Button type="button" variant="outline" onClick={() => abortRef.current?.abort()}>
              Cancel
            </Button>
          ) : phase.kind === "converting" ? null : phase.kind === "done" ? (
            <Button type="button" onClick={onAddAnother}>
              Add another
            </Button>
          ) : (
            <>
              {step > 0 && (
                <Button type="button" variant="ghost" onClick={() => setStep(step - 1)}>
                  Back
                </Button>
              )}
              <Button type="submit" disabled={step < PUBLISH && !canLeave[step]}>
                {step < PUBLISH ? "Next" : "Upload and convert"}
              </Button>
            </>
          )}
        </CardFooter>
      </form>
    </Card>
  );
};

export default UploadPanel;
