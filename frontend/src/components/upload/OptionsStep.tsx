import { ChevronDown } from "lucide-react";

import FormField from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import useCrsInfo from "@/hooks/map/useCrsInfo";

/** Conversion settings as the form holds them (the height offset as typed). */
export interface LayerOptions {
  crs: string;
  upAxis: "z" | "y";
  axisOrder: "auto" | "xy" | "crs";
  heightOffset: string;
}

interface Props {
  options: LayerOptions;
  onChange: (change: Partial<LayerOptions>) => void;
  /** The CRS found in the zip's .prj file, shown as the field's placeholder. */
  prjCrs: string | null | undefined;
}

/** Upload step 3: the coordinate system, checked as you type, and advanced settings. */
const OptionsStep = ({ options, onChange, prjCrs }: Props) => {
  const crsInfo = useCrsInfo(options.crs);

  return (
    <>
      <FormField
        label="Coordinate system"
        hint="EPSG code or WKT. Needed when the zip has no .prj file."
      >
        {(id) => (
          <Input
            id={id}
            type="text"
            value={options.crs}
            placeholder={prjCrs ?? "From the .prj file"}
            onChange={(e) => onChange({ crs: e.target.value })}
          />
        )}
      </FormField>
      {options.crs.trim() && (crsInfo.data || crsInfo.error) && (
        <p
          aria-live="polite"
          className={`-mt-2 text-xs ${crsInfo.data?.known ? "text-muted-foreground" : "text-destructive"}`}
          title={crsInfo.data?.area_of_use ?? undefined}
        >
          {!crsInfo.data
            ? crsInfo.error?.message
            : crsInfo.data.known
              ? `${crsInfo.data.name} · ${crsInfo.data.units.join(", ")}`
              : "Unknown CRS"}
        </p>
      )}

      <Collapsible className="flex flex-col gap-4">
        <CollapsibleTrigger asChild>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="group -mx-2 self-start text-muted-foreground"
          >
            Advanced
            <ChevronDown className="transition-transform group-data-[state=open]:rotate-180" />
          </Button>
        </CollapsibleTrigger>
        <CollapsibleContent className="flex flex-col gap-4">
          <FormField label="Height axis">
            {(id) => (
              <Select
                value={options.upAxis}
                onValueChange={(value) => onChange({ upAxis: value as LayerOptions["upAxis"] })}
              >
                <SelectTrigger id={id} className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="z">Z (most GIS exports)</SelectItem>
                  <SelectItem value="y">Y (most 3D modelling tools)</SelectItem>
                </SelectContent>
              </Select>
            )}
          </FormField>
          <FormField label="Axis order">
            {(id) => (
              <Select
                value={options.axisOrder}
                onValueChange={(value) =>
                  onChange({ axisOrder: value as LayerOptions["axisOrder"] })
                }
              >
                <SelectTrigger id={id} className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="auto">Automatic</SelectItem>
                  <SelectItem value="xy">Easting / longitude first</SelectItem>
                  <SelectItem value="crs">As the CRS defines</SelectItem>
                </SelectContent>
              </Select>
            )}
          </FormField>
          <FormField label="Height offset (m)">
            {(id) => (
              <Input
                id={id}
                type="number"
                step="any"
                value={options.heightOffset}
                onChange={(e) => onChange({ heightOffset: e.target.value })}
              />
            )}
          </FormField>
        </CollapsibleContent>
      </Collapsible>
    </>
  );
};

export default OptionsStep;
