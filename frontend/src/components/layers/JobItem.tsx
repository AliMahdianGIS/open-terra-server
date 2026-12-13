import { X } from "lucide-react";

import TileGlyph from "@/components/layers/TileGlyph";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { type default as Job, isActive } from "@/entities/jobs/Job";
import useCancelJob from "@/hooks/jobs/useCancelJob";

/** A layer still converting (with its progress and a cancel button), or one that failed. */
const JobItem = ({ job }: { job: Job }) => {
  const cancelJob = useCancelJob();
  const active = isActive(job);
  const percent = Math.round(job.progress * 100);

  return (
    <li className="flex items-start gap-3 rounded-lg py-2.5 pl-3">
      <TileGlyph state={active ? "building" : "failed"} className="mt-px" />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <span className="truncate text-sm" title={job.title}>
          {job.title}
        </span>
        {active ? (
          <>
            <Progress
              value={job.progress * 100}
              className="h-1 *:data-[slot=progress-indicator]:bg-linear-to-r *:data-[slot=progress-indicator]:from-primary *:data-[slot=progress-indicator]:to-ring"
            />
            <span
              className="truncate text-xs text-muted-foreground tabular-nums"
              title={job.step}
            >
              {job.status === "queued" ? "Waiting…" : `Converting… ${percent}%`}
            </span>
          </>
        ) : (
          <span className="line-clamp-2 text-xs text-destructive" title={job.error}>
            {job.error.split("\n")[0]}
          </span>
        )}
      </div>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        className="mr-1 text-muted-foreground hover:text-foreground"
        aria-label={active ? `Cancel ${job.title}` : `Dismiss ${job.title}`}
        title={active ? "Cancel conversion" : "Dismiss"}
        disabled={
          cancelJob.isPending ||
          (job.status === "running" && cancelJob.isSuccess)
        }
        onClick={() => cancelJob.mutate(job.id)}
      >
        <X />
      </Button>
    </li>
  );
};

export default JobItem;
