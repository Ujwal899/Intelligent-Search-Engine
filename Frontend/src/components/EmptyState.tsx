import { ServerCrash, Sparkles } from "lucide-react";

interface Props {
  variant: "idle" | "no-results" | "error";
  query?: string;
  errorDetail?: string;
}

export function EmptyState({
  variant,
  query,
  errorDetail,
}: Props) {
  if (variant === "idle") {
    return (
      <div className="flex flex-col items-center gap-3 py-16 text-center">
        <div className="rounded-full bg-brand-muted p-3 text-brand">
          <Sparkles className="h-5 w-5" />
        </div>
        <p className="text-sm text-muted-foreground">
          Try{" "}
          <span className="mono rounded bg-surface px-1.5 py-0.5 text-xs">
            climate change
          </span>
          ,{" "}
          <span className="mono rounded bg-surface px-1.5 py-0.5 text-xs">
            taj mahal
          </span>{" "}
          or a boolean query like{" "}
          <span className="mono rounded bg-surface px-1.5 py-0.5 text-xs">
            cricket AND bat
          </span>
          .
        </p>
      </div>
    );
  }

  if (variant === "no-results") {
    return (
      <div className="py-16 text-center">
        <p className="text-sm text-muted-foreground">
          No matches for{" "}
          <span className="mono font-semibold text-foreground">{query}</span>.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center gap-3 py-16 text-center">
      <div className="rounded-full bg-destructive/10 p-3 text-destructive">
        <ServerCrash className="h-5 w-5" />
      </div>
      <p className="max-w-md text-sm text-muted-foreground">
        Couldn't reach the search backend. Make sure the Flask server is running on{" "}
        <span className="mono">http://localhost:5000</span>.
      </p>
      {errorDetail && (
        <p className="mono text-xs text-muted-foreground/70">{errorDetail}</p>
      )}
    </div>
  );
}
