import { FileArchive, Upload } from "lucide-react";
import { type DragEvent, useState } from "react";

import { cn } from "cn";

interface Props {
  id: string;
  file: File | null;
  accept: string;
  disabled?: boolean;
  onChange: (file: File | null) => void;
}

/** A file input shown as a drop zone: click to browse, or drop a file on it. */
const FileDrop = ({ id, file, accept, disabled, onChange }: Props) => {
  const [dragging, setDragging] = useState(false);

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    if (!disabled) onChange(event.dataTransfer.files[0] ?? null);
  };

  return (
    <label
      htmlFor={id}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      className={cn(
        "flex cursor-pointer items-center gap-3 *:pointer-events-none rounded-md border border-dashed border-input px-3 py-3 transition-colors hover:border-primary/60 has-[:focus-visible]:border-ring has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
        dragging && "border-primary bg-primary/10",
        file && "border-solid",
        disabled && "pointer-events-none opacity-50",
      )}
    >
      <input
        id={id}
        type="file"
        accept={accept}
        disabled={disabled}
        className="sr-only"
        onChange={(e) => onChange(e.target.files?.[0] ?? null)}
      />
      <span className="grid size-9 shrink-0 place-items-center rounded-md bg-muted text-muted-foreground">
        {file ? <FileArchive className="size-4 text-primary" /> : <Upload className="size-4" />}
      </span>
      {file ? (
        <span className="flex min-w-0 flex-col">
          <span className="truncate text-sm">{file.name}</span>
          <span className="text-xs text-muted-foreground tabular-nums">
            {formatSize(file.size)}. Click to choose another.
          </span>
        </span>
      ) : (
        <span className="flex flex-col">
          <span className="text-sm">Choose a zip file</span>
          <span className="text-xs text-muted-foreground">or drop it here</span>
        </span>
      )}
    </label>
  );
};

export default FileDrop;

const formatSize = (bytes: number): string => {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
};
