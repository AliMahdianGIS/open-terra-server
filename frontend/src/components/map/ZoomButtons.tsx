import useMapStore from "@/store";

const button =
  "grid size-7 place-items-center rounded-md bg-popover/95 text-foreground shadow-lg shadow-black/30 ring-1 ring-foreground/10 backdrop-blur-md transition-colors hover:bg-secondary hover:text-secondary-foreground active:bg-secondary/80 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none";

/** A plus or minus in a round-capped stroke. */
const Sign = ({ plus }: { plus?: boolean }) => (
  <svg
    viewBox="0 0 16 16"
    aria-hidden="true"
    className="size-3.5"
    stroke="currentColor"
    strokeWidth="1.75"
    strokeLinecap="round"
  >
    <path d="M3.5 8h9" />
    {plus && <path d="M8 3.5v9" />}
  </svg>
);

/** Zoom in and out, each step halving or doubling the camera's height above the ground. */
const ZoomButtons = () => {
  const viewer = useMapStore((s) => s.viewer);
  if (!viewer) return null;

  const camera = viewer.camera;
  const height = () => camera.positionCartographic.height;

  return (
    <div className="flex flex-col gap-1">
      <button
        type="button"
        aria-label="Zoom in"
        title="Zoom in"
        onClick={() => camera.zoomIn(height() / 2)}
        className={button}
      >
        <Sign plus />
      </button>
      <button
        type="button"
        aria-label="Zoom out"
        title="Zoom out"
        onClick={() => camera.zoomOut(height())}
        className={button}
      >
        <Sign />
      </button>
    </div>
  );
};

export default ZoomButtons;
