import { isRouteErrorResponse, Link, useRouteError } from "react-router";

import { Button } from "@/components/ui/button";

const ErrorPage = () => {
  const error = useRouteError();

  return (
    <main className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
      <h1 className="text-2xl font-semibold">Oops</h1>
      <p className="text-muted-foreground">
        {isRouteErrorResponse(error)
          ? "This page does not exist."
          : "An unexpected error occurred."}
      </p>
      <Button asChild variant="secondary">
        <Link to="/">Back to the map</Link>
      </Button>
    </main>
  );
};

export default ErrorPage;
