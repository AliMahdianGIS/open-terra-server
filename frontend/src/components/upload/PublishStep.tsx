import UploadStatus, { type UploadPhase } from "@/components/upload/UploadStatus";
import useCrsInfo from "@/hooks/map/useCrsInfo";

interface Props {
  fileName: string | undefined;
  title: string;
  crs: string;
  prjCrs: string | null | undefined;
  phase: UploadPhase;
}

/** Upload step 4: a summary of what will be published, then the upload's progress. */
const PublishStep = ({ fileName, title, crs, prjCrs, phase }: Props) => {
  // Already cached by the options step, so this shows the CRS name without a new request.
  const crsInfo = useCrsInfo(crs);

  return (
    <>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm wrap-anywhere">
        <dt className="text-muted-foreground">File</dt>
        <dd>{fileName}</dd>
        <dt className="text-muted-foreground">Title</dt>
        <dd>{title}</dd>
        <dt className="text-muted-foreground">CRS</dt>
        <dd>{crsInfo.data?.name ?? (crs.trim() || prjCrs || "From the .prj file")}</dd>
      </dl>
      <UploadStatus phase={phase} />
    </>
  );
};

export default PublishStep;
