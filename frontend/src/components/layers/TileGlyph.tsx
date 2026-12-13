import { cn } from "cn";

export type TileState = "shown" | "hidden" | "building" | "failed";

const faces = {
  top: "M10 2 17 6 10 10 3 6Z",
  left: "M3 6 10 10 10 18 3 14Z",
  right: "M10 10 17 6 17 14 10 18Z",
};

/** Per state: classes for the top, left and right faces. Shown is the logo's tower. */
const styles: Record<TileState, [string, string, string]> = {
  shown: ["fill-ring", "fill-primary", "fill-secondary-foreground"],
  hidden: Array(3).fill("fill-transparent stroke-muted-foreground/70") as [string, string, string],
  building: [
    "fill-ring/40 stroke-primary motion-safe:animate-pulse",
    "fill-transparent stroke-primary",
    "fill-transparent stroke-primary",
  ],
  failed: Array(3).fill("fill-destructive/10 stroke-destructive") as [string, string, string],
};

/** A 3D tile drawn in isometric view: a layer's state at a glance. */
const TileGlyph = ({ state, className }: { state: TileState; className?: string }) => {
  const [top, left, right] = styles[state];
  return (
    <svg
      viewBox="0 0 20 20"
      aria-hidden="true"
      className={cn("size-5 shrink-0 [&_path]:motion-safe:transition-colors", className)}
      strokeWidth="1.25"
      strokeLinejoin="round"
    >
      <path d={faces.left} className={left} />
      <path d={faces.right} className={right} />
      <path d={faces.top} className={top} />
    </svg>
  );
};

export default TileGlyph;
