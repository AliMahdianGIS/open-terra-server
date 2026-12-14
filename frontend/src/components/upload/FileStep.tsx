import FileDrop from "@/components/upload/FileDrop";
import FormField from "@/components/FormField";

interface Props {
  file: File | null;
  onChange: (file: File | null) => void;
}

/** Upload step 1: pick the zip. */
const FileStep = ({ file, onChange }: Props) => (
  <FormField
    label="Zip of OBJ or Rhino 3DM files"
    hint="For OBJ, include the .mtl files and textures. Add a .prj file if you have one."
  >
    {(id) => <FileDrop id={id} file={file} accept=".zip,application/zip" onChange={onChange} />}
  </FormField>
);

export default FileStep;
