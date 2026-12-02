import { type ReactNode, useId } from "react";

import { Label } from "@/components/ui/label";

interface Props {
  label: string;
  hint?: string;
  /** Renders the control; gets the id to put on it so the label points at it. */
  children: (id: string) => ReactNode;
}

/** A labelled form field with an optional hint below. */
const FormField = ({ label, hint, children }: Props) => {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children(id)}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
};

export default FormField;
