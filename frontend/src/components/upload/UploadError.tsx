import { ChevronDown, CircleAlert, Copy } from "lucide-react";
import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";

/**
 * A failed upload: the first line of the server's message, with the rest (such as the
 * converter's last output lines) folded away and a button to copy the whole message.
 */
const UploadError = ({ message }: { message: string }) => {
  const [copied, setCopied] = useState(false);
  const [first, ...rest] = message.split("\n");
  // The runner ends its first line with "Last output:"; the output itself is folded below.
  const summary = first.replace(/\s*Last output:$/, "");
  const details = rest.join("\n").trim();

  const copy = () =>
    navigator.clipboard.writeText(message).then(
      () => setCopied(true),
      () => setCopied(false),
    );

  return (
    <Alert variant="destructive">
      <CircleAlert />
      <AlertDescription className="flex min-w-0 flex-col gap-2 wrap-anywhere">
        <p>{summary}</p>
        <div className="flex flex-wrap items-center gap-1">
          {details && (
            <Collapsible className="contents">
              <CollapsibleTrigger asChild>
                <Button type="button" variant="ghost" size="sm" className="group -ml-2">
                  Converter output
                  <ChevronDown className="transition-transform group-data-[state=open]:rotate-180" />
                </Button>
              </CollapsibleTrigger>
              <CollapsibleContent className="order-last w-full">
                <pre className="max-h-48 overflow-auto rounded-md bg-muted p-2 text-xs whitespace-pre-wrap text-muted-foreground">
                  {details}
                </pre>
              </CollapsibleContent>
            </Collapsible>
          )}
          <Button type="button" variant="ghost" size="sm" onClick={copy}>
            <Copy />
            {copied ? "Copied" : "Copy details"}
          </Button>
        </div>
      </AlertDescription>
    </Alert>
  );
};

export default UploadError;
