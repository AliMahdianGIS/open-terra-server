import { X } from "lucide-react";
import { type FormEvent, useState } from "react";

import FileStep from "@/components/upload/FileStep";
import OptionsStep, { type LayerOptions } from "@/components/upload/OptionsStep";
import PublishStep from "@/components/upload/PublishStep";
import ReviewStep from "@/components/upload/ReviewStep";
import StepBar from "@/components/upload/StepBar";
import UploadPanelFooter from "@/components/upload/UploadPanelFooter";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import useLayerUpload, { type LayerFields } from "@/hooks/layers/useLayerUpload";
import useZipCheck from "@/hooks/layers/useZipCheck";

const STEPS = ["File", "Review", "Options", "Publish"] as const;
const PUBLISH = STEPS.length - 1;

const DEFAULT_OPTIONS: LayerOptions = {
  crs: "",
  upAxis: "z",
  axisOrder: "auto",
  heightOffset: "0",
};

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
  const [options, setOptions] = useState<LayerOptions>(DEFAULT_OPTIONS);
  const { phase, start, pause, resume, abort } = useLayerUpload();
  const zipCheck = useZipCheck(file);
  const prjCrs = zipCheck.data?.prjCrs;
  const zipErrors = zipCheck.data?.errors ?? [];
  const zipWarnings =
    zipCheck.data && !prjCrs && !options.crs.trim()
      ? ["No .prj file in the zip: enter the coordinate system under Options."]
      : [];
  // Each step blocks only on what will certainly fail: a check still running or a read
  // error the server may cope with doesn't stop the upload.
  const canLeave = [
    file !== null,
    title.trim() !== "" && zipErrors.length === 0,
    zipWarnings.length === 0,
  ];

  const pickFile = (picked: File | null) => {
    setFile(picked);
    if (picked && !title) setTitle(picked.name.replace(/\.zip$/i, ""));
  };

  // Enter in a field moves on, like the footer's main button.
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (step < PUBLISH) {
      if (canLeave[step]) setStep(step + 1);
    } else if (file && (phase.kind === "idle" || phase.kind === "error")) {
      void start(file, toLayerFields(title, options));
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
              disabled={phase.kind === "uploading" && !phase.paused}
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
              prjCrs={prjCrs}
            />
          )}
          {step === PUBLISH && (
            <PublishStep
              fileName={file?.name}
              title={title.trim()}
              crs={options.crs}
              prjCrs={prjCrs}
              phase={phase}
            />
          )}
        </CardContent>

        <CardFooter className="justify-end gap-2 bg-transparent">
          <UploadPanelFooter
            phase={phase}
            isFirst={step === 0}
            isLast={step === PUBLISH}
            canGoOn={canLeave[step] ?? true}
            onBack={() => setStep(step - 1)}
            onPauseUpload={pause}
            onResumeUpload={resume}
            onAbortUpload={abort}
            onAddAnother={onAddAnother}
          />
        </CardFooter>
      </form>
    </Card>
  );
};

export default UploadPanel;

const toLayerFields = (title: string, options: LayerOptions): LayerFields => ({
  title: title.trim(),
  crs: options.crs.trim() || undefined,
  up_axis: options.upAxis,
  axis_order: options.axisOrder,
  height_offset: Number(options.heightOffset) || 0,
});
