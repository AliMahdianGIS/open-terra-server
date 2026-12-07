import { Plus } from "lucide-react";

import LayersPanel from "@/components/layers/LayersPanel";
import Wordmark from "@/components/layout/Wordmark";
import { Button } from "@/components/ui/button";

interface Props {
  /** Whether the add-layer panel is open; the button is disabled while it is. */
  adding: boolean;
  onAddLayer: () => void;
}

/** The panel docked beside the map: the product name, the layer legend and "Add layer". */
const Sidebar = ({ adding, onAddLayer }: Props) => (
  <aside className="flex max-h-[45vh] shrink-0 flex-col border-t bg-sidebar text-sidebar-foreground md:max-h-none md:w-72 md:border-t-0 md:border-r">
    <header className="border-b px-5 py-3 md:py-4">
      <Wordmark />
    </header>
    <LayersPanel />
    <div className="border-t p-3">
      <Button
        type="button"
        size="lg"
        className="w-full"
        disabled={adding}
        onClick={onAddLayer}
      >
        <Plus />
        Add layer
      </Button>
    </div>
  </aside>
);

export default Sidebar;
