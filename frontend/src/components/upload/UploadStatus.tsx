import { CircleCheck } from "lucide-react";

import UploadError from "@/components/upload/UploadError";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Progress } from "@/components/ui/progress";
import type Job from "@/entities/jobs/Job";
import type { UploadProgress } from "@/services/tus-upload";

export type UploadPhase =
  | { kind: "idle" }
  | ({ kind: "uploading"; paused: boolean } & UploadProgress)
  | { kind: "converting"; job: Job }
  | { kind: "done"; job: Job }
  | { kind: "error"; message: string };

/** Progress, result or error of a layer upload. */
const UploadStatus = ({ phase }: { phase: UploadPhase }) => {
  switch (phase.kind) {
    case "uploading":
      return (
        <div className="flex flex-col gap-2 text-sm">
          <Progress value={phase.fraction * 100} />
          <span className="tabular-nums">
            {phase.paused ? (
              `Paused at ${Math.floor(phase.fraction * 100)}%`
            ) : phase.fraction >= 1 ? (
              "Starting the conversion…"
            ) : (
              <>
                Uploading… {Math.floor(phase.fraction * 100)}%
                {phase.rate !== undefined && ` · ${formatRate(phase.rate)}`}
                {phase.estimated !== undefined &&
                  ` · ${formatElapsed(phase.estimated * 1000)} left`}
              </>
            )}
          </span>
          {phase.paused && (
            <span className="text-xs text-muted-foreground">
              Resume continues where it stopped, also after closing this page: pick the same
              file again.
            </span>
          )}
        </div>
      );
    case "converting":
      return (
        <div className="flex flex-col gap-2 text-sm">
          <Progress value={phase.job.progress * 100} />
          <span className="tabular-nums">
            {phase.job.status === "queued"
              ? "Waiting for a worker…"
              : `Converting… ${Math.round(phase.job.progress * 100)}%`}
          </span>
          {phase.job.step && (
            <span className="truncate text-xs text-muted-foreground" title={phase.job.step}>
              {phase.job.step}
            </span>
          )}
          <span className="text-xs text-muted-foreground">
            You can close this panel: the layers list shows the progress.
          </span>
        </div>
      );
    case "done":
      return (
        <Alert>
          <CircleCheck className="text-chart-3" />
          <AlertTitle>Added “{phase.job.title}”.</AlertTitle>
          {phase.job.warnings.length > 0 && (
            <AlertDescription>
              <ul className="list-disc pl-4 text-amber-300">
                {phase.job.warnings.map((warning) => (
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
