import { CircleAlert, FileCheck, LoaderCircle } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { ZipCheck } from "@/services/zip-check";

interface Props {
  check: ZipCheck | undefined;
  /** Why the zip could not be read, if it couldn't. */
  readError: string | null;
  errors: string[];
  /** Warnings found together with the form, such as no CRS anywhere. */
  warnings: string[];
}

/** What a chosen zip holds, and what would make its conversion fail. */
const ZipSummary = ({ check, readError, errors, warnings: formWarnings }: Props) => {
  if (readError)
    return (
      <Alert variant="destructive">
        <CircleAlert />
        <AlertDescription>This file can't be read as a zip: {readError}</AlertDescription>
      </Alert>
    );
  if (!check)
    return (
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <LoaderCircle className="size-3.5 animate-spin motion-reduce:animate-none" />
        Checking the zip…
      </p>
    );

  const warnings = [...formWarnings, ...check.warnings];
  return (
    <Alert variant={errors.length ? "destructive" : "default"}>
      {errors.length ? <CircleAlert /> : <FileCheck className="text-chart-3" />}
      <AlertTitle className="tabular-nums">
        {check.objCount} OBJ, {check.rhinoCount} 3DM, {check.mtlCount} MTL, {check.textureCount} textures
      </AlertTitle>
      <AlertDescription className="[overflow-wrap:anywhere]">
        <p>CRS: {check.prjCrs ? `${check.prjCrs} (from .prj)` : "no .prj file"}</p>
        {(errors.length > 0 || warnings.length > 0) && (
          <ul className="list-disc pl-4">
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
            {warnings.map((w) => (
              <li key={w} className="text-amber-700">
                {w}
              </li>
            ))}
          </ul>
        )}
      </AlertDescription>
    </Alert>
  );
};

export default ZipSummary;
