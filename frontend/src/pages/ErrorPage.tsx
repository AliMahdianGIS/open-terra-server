import { isRouteErrorResponse, Link, useRouteError } from "react-router";

import Wordmark from "@/components/layout/Wordmark";
import { Button } from "@/components/ui/button";

const ErrorPage = () => {
  const error = useRouteError();
  const notFound = isRouteErrorResponse(error) && error.status === 404;

  return (
    <main className="flex h-full flex-col items-start justify-center gap-6 px-8 sm:px-16">
      <Wordmark />
      <div className="flex max-w-md flex-col gap-2">
        <h1 className="text-2xl font-semibold font-stretch-112%">
          {notFound ? "This page does not exist" : "Something went wrong"}
        </h1>
        <p className="text-pretty text-muted-foreground">
          {notFound
            ? "Check the address, or go back to the map to see your layers."
            : "The app hit an unexpected error. Reload the page, or go back to the map."}
        </p>
      </div>
      <Button asChild size="lg">
        <Link to="/">Back to the map</Link>
      </Button>
    </main>
  );
};

export default ErrorPage;
