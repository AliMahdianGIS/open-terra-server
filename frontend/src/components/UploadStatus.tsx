import { CircleCheck } from "lucide-react";

import UploadError from "@/components/UploadError";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Progress } from "@/components/ui/progress";
import type PublishedLayer from "@/entities/PublishedLayer";
import type { UploadProgress } from "@/hooks/useAddLayer";
import useNow from "@/hooks/useNow";

export type UploadPhase =
  | { kind: "idle" }
  | ({ kind: "uploading" } & UploadProgress)
  | { kind: "converting"; since: number }
  | { kind: "done"; layer: PublishedLayer }
  | { kind: "error"; message: string };

/** Progress, result or error of a layer upload. */
const UploadStatus = ({ phase }: { phase: UploadPhase }) => {
  const now = useNow(phase.kind === "converting");

  switch (phase.kind) {
    case "uploading":
      return (
        <div className="flex flex-col gap-2 text-sm">
          <Progress value={phase.fraction * 100} />
          <span className="tabular-nums">
            Uploading… {Math.round(phase.fraction * 100)}%
            {phase.rate !== undefined && ` · ${formatRate(phase.rate)}`}
            {phase.estimated !== undefined && ` · ${formatElapsed(phase.estimated * 1000)} left`}
          </span>
        </div>
      );
    case "converting":
      return (
        <div className="flex flex-col gap-2 text-sm">
          <Progress value={null} />
          <span className="tabular-nums">Converting to 3D Tiles… {formatElapsed(now - phase.since)}</span>
          <span className="text-xs text-muted-foreground">
            Large datasets can take many minutes. Keep this page open.
          </span>
        </div>
      );
    case "done":
      return (
        <Alert>
          <CircleCheck className="text-chart-3" />
          <AlertTitle>Added “{phase.layer.title}”.</AlertTitle>
          {phase.layer.warnings.length > 0 && (
            <AlertDescription>
              <ul className="list-disc pl-4 text-amber-300">
                {phase.layer.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </AlertDescription>
          )}
        </Alert>
      );
    case "error":
      return <UploadError message={phase.message} />;
    default:
      return null;
  }
};

export default UploadStatus;

const formatElapsed = (ms: number): string => {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
};

const formatRate = (bytesPerSecond: number): string =>
  bytesPerSecond >= 1e6
    ? `${(bytesPerSecond / 1e6).toFixed(1)} MB/s`
    : `${Math.round(bytesPerSecond / 1e3)} kB/s`;
