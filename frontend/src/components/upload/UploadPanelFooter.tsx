import type { UploadPhase } from "@/components/upload/UploadStatus";
import { Button } from "@/components/ui/button";
import useCancelJob from "@/hooks/jobs/useCancelJob";

interface Props {
  phase: UploadPhase;
  /** True on the first step, which has no Back button. */
  isFirst: boolean;
  /** True on the last step, where the main button starts the upload. */
  isLast: boolean;
  /** Whether the current step is complete enough to move on. */
  canGoOn: boolean;
  onBack: () => void;
  onPauseUpload: () => void;
  onResumeUpload: () => void;
  onAbortUpload: () => void;
  onAddAnother: () => void;
}

/** The upload panel's buttons: navigation, cancel while busy, or start over when done. */
const UploadPanelFooter = ({
  phase,
  isFirst,
  isLast,
  canGoOn,
  onBack,
  onPauseUpload,
  onResumeUpload,
  onAbortUpload,
  onAddAnother,
}: Props) => {
  const cancelJob = useCancelJob();

  switch (phase.kind) {
    case "uploading":
      return (
        <>
          <Button type="button" variant="ghost" onClick={onAbortUpload}>
            Cancel
          </Button>
          {phase.fraction < 1 && (
            <Button
              type="button"
              variant="outline"
              onClick={phase.paused ? onResumeUpload : onPauseUpload}
            >
              {phase.paused ? "Resume" : "Pause"}
            </Button>
          )}
        </>
      );
    case "converting":
      return (
        <Button
          type="button"
          variant="outline"
          disabled={cancelJob.isPending}
          onClick={() => cancelJob.mutate(phase.job.id)}
        >
          Cancel
        </Button>
      );
    case "done":
      return (
        <Button type="button" onClick={onAddAnother}>
          Add another
        </Button>
      );
    default:
      return (
        <>
          {!isFirst && (
            <Button type="button" variant="ghost" onClick={onBack}>
              Back
            </Button>
          )}
          {/* A submit button, so Enter in a field does the same. */}
          <Button type="submit" disabled={!isLast && !canGoOn}>
            {isLast ? "Upload and convert" : "Next"}
          </Button>
        </>
      );
  }
};

export default UploadPanelFooter;
