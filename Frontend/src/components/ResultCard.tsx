import { ExternalLink } from "lucide-react";

import { highlight } from "@/lib/highlight";
import type { SearchHit } from "@/lib/searchApi";
import { cn } from "@/lib/utils";

interface Props {
  hit: SearchHit;
  index: number;
}

function scoreColor(score: number) {
  if (score >= 0.5) return "text-score-high";
  if (score >= 0.2) return "text-score-mid";
  return "text-score-low";
}

export function ResultCard({ hit, index }: Props) {
  const sourceLabel = hit.source === "wikipedia" ? "wikipedia" : "dataset";

  return (
    <article
      className="group rounded-2xl border border-transparent p-5 transition-all hover:border-hairline hover:bg-surface-elevated"
      style={{ animationDelay: `${index * 30}ms` }}
    >
      <div className="mb-1 flex items-center gap-2 text-xs text-muted-foreground">
        <span className="mono">
          {sourceLabel}/{hit.id}
        </span>
        <span>&bull;</span>
        <span className={cn("mono font-semibold", scoreColor(hit.score))}>
          score {hit.score.toFixed(3)}
        </span>
        {hit.category && (
          <>
            <span>&bull;</span>
            <span className="capitalize">{hit.category}</span>
          </>
        )}
      </div>

      {hit.url ? (
        <a
          href={hit.url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-2 text-lg font-semibold leading-snug text-foreground hover:text-brand"
        >
          <span>{highlight(hit.title, hit.matched_terms)}</span>
          <ExternalLink className="h-4 w-4 opacity-60" />
        </a>
      ) : (
        <h3 className="text-lg font-semibold leading-snug text-foreground">
          {highlight(hit.title, hit.matched_terms)}
        </h3>
      )}

      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
        {highlight(hit.snippet, hit.matched_terms)}
      </p>
    </article>
  );
}
