import FormField from "@/components/FormField";
import ZipSummary from "@/components/upload/ZipSummary";
import { Input } from "@/components/ui/input";
import type { ZipCheck } from "@/services/zip-check";

interface Props {
  check: ZipCheck | undefined;
  readError: string | null;
  errors: string[];
  warnings: string[];
  title: string;
  onTitleChange: (title: string) => void;
}

/** Upload step 2: what the zip holds, and the layer's title. */
const ReviewStep = ({ check, readError, errors, warnings, title, onTitleChange }: Props) => (
  <>
    <ZipSummary check={check} readError={readError} errors={errors} warnings={warnings} />
    <FormField label="Title">
      {(id) => (
        <Input
          id={id}
          type="text"
          value={title}
          maxLength={255}
          required
          onChange={(e) => onTitleChange(e.target.value)}
        />
      )}
    </FormField>
  </>
);

export default ReviewStep;
