interface Props {
  steps: readonly string[];
  /** Index of the current step; it and the steps before it are highlighted. */
  current: number;
}

/** A row of step names that shows how far through a flow the user is. */
const StepBar = ({ steps, current }: Props) => (
  <ol className="col-span-full flex gap-1 text-xs">
    {steps.map((name, i) => (
      <li
        key={name}
        aria-current={i === current ? "step" : undefined}
        className={`flex-1 border-t-2 pt-1 ${
          i <= current ? "border-primary text-foreground" : "border-border text-muted-foreground"
        }`}
      >
        {name}
      </li>
    ))}
  </ol>
);

export default StepBar;
