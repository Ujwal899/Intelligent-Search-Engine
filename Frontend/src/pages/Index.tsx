import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

import { EmptyState } from "@/components/EmptyState";
import { ResultCard } from "@/components/ResultCard";
import { SearchBar } from "@/components/SearchBar";
import { search, type SearchHit, type SearchResponse } from "@/lib/searchApi";
import { cn } from "@/lib/utils";

type Mode = "ranked" | "boolean" | "phrase";

const MODES: { id: Mode; label: string; hint: string }[] = [
  { id: "ranked", label: "Ranked", hint: "local relevance scoring" },
  { id: "boolean", label: "Boolean", hint: "AND / OR / NOT" },
  { id: "phrase", label: "Phrase", hint: "exact phrase matches" },
];

export default function Index() {
  const [query, setQuery] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [mode, setMode] = useState<Mode>("ranked");
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<SearchHit[]>([]);

  const [history, setHistory] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("ise_history") || "[]");
    } catch {
      return [];
    }
  });

  const heroMode = !submitted;

  useEffect(() => {
    document.title = submitted
      ? `${submitted} - Intelligent Search`
      : "Intelligent Search Engine";

    const desc =
      "A local-first search app with a broader knowledge dataset and optional Wikipedia fallback.";

    let meta = document.querySelector('meta[name="description"]');
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute("name", "description");
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", desc);
  }, [submitted]);

  const runSearch = async (nextQuery: string, nextMode: Mode = mode) => {
    const trimmed = nextQuery.trim();
    if (!trimmed) return;

    setSubmitted(trimmed);
    setLoading(true);
    setError(null);

    try {
      const res = await search({ q: trimmed, mode: nextMode, k: 20 });
      setData(res);
      setResults(res?.results || []);

      setHistory((current) => {
        const next = [trimmed, ...current.filter((item) => item !== trimmed)].slice(0, 8);
        localStorage.setItem("ise_history", JSON.stringify(next));
        return next;
      });
    } catch (e: any) {
      setError(e?.message || "Network error");
      setData(null);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className={cn(
        "min-h-screen bg-background transition-all",
        heroMode ? "grid place-items-center" : "",
      )}
    >
      <main
        className={cn(
          "mx-auto w-full max-w-3xl px-5",
          heroMode ? "pb-24" : "pt-6 pb-24",
        )}
      >
        {heroMode ? (
          <div className="mb-8 text-center">
            <div className="mb-4 inline-flex items-center gap-1.5 rounded-full border border-hairline bg-surface-elevated px-3 py-1 text-xs text-muted-foreground">
              <Sparkles className="h-3 w-3 text-brand" />
              <span className="mono">local-first search</span>
            </div>
            <h1 className="text-5xl font-bold leading-tight tracking-tight md:text-6xl">
              <span className="gradient-title">Intelligent</span>
              <br />
              <span className="text-foreground">Search Engine</span>
            </h1>
            <p className="mx-auto mt-3 max-w-md text-sm text-muted-foreground">
              Search the local dataset first, then fall back to Wikipedia when the
              dataset does not have enough coverage.
            </p>
          </div>
        ) : (
          <header className="mb-5 flex items-center justify-between">
            <button
              onClick={() => {
                setSubmitted("");
                setData(null);
                setQuery("");
                setResults([]);
              }}
              className="text-lg font-bold tracking-tight"
            >
              <span className="gradient-title">Intelligent</span>
              <span className="text-foreground">.search</span>
            </button>
          </header>
        )}

        <SearchBar
          value={query}
          onChange={setQuery}
          onSubmit={(value) => runSearch(value)}
          loading={loading}
          autoFocus
          size={heroMode ? "hero" : "compact"}
        />

        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          {MODES.map((item) => (
            <button
              key={item.id}
              onClick={() => {
                setMode(item.id);
                if (submitted) runSearch(submitted, item.id);
              }}
              className={cn(
                "rounded-full px-3 py-1 text-xs font-medium transition-colors",
                mode === item.id
                  ? "bg-foreground text-background"
                  : "border border-hairline text-muted-foreground hover:bg-surface",
              )}
              title={item.hint}
            >
              {item.label}
            </button>
          ))}
          <span className="ml-1 hidden text-xs text-muted-foreground sm:inline">
            {MODES.find((item) => item.id === mode)?.hint}
          </span>
        </div>

        {heroMode && history.length > 0 && (
          <div className="mt-6 flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-muted-foreground">Recent:</span>
            {history.map((item) => (
              <button
                key={item}
                onClick={() => {
                  setQuery(item);
                  runSearch(item);
                }}
                className="rounded-full border border-hairline bg-surface-elevated px-2.5 py-1 text-xs text-foreground/80 hover:bg-surface"
              >
                {item}
              </button>
            ))}
          </div>
        )}

        <section className="mt-6">
          {error && <EmptyState variant="error" errorDetail={error} />}
          {!error && !submitted && <EmptyState variant="idle" />}
          {!error && submitted && data && data.results?.length === 0 && (
            <EmptyState variant="no-results" query={submitted} />
          )}

          {!error && results.length > 0 && (
            <>
              <div className="mb-3 flex items-center justify-between gap-3 text-xs text-muted-foreground">
                <span>
                  About <strong className="text-foreground">{data?.total}</strong> results
                  <span className="mono"> ({data?.took_ms?.toFixed(1)} ms)</span>
                </span>
                <span className="text-right">
                  {data?.source_summary?.used_fallback
                    ? "dataset + Wikipedia fallback"
                    : "dataset only"}
                </span>
              </div>

              {data?.warning && (
                <p className="mb-3 text-xs text-amber-700">{data.warning}</p>
              )}

              <div className="space-y-2">
                {results.map((hit, i) => (
                  <ResultCard key={`${hit.source || "local"}-${hit.id}`} hit={hit} index={i} />
                ))}
              </div>
            </>
          )}
        </section>

        <footer className="mt-16 border-t border-hairline pt-5 text-center text-xs text-muted-foreground">
          Backend:{" "}
          <span className="mono">
            {import.meta.env.VITE_API_URL || "http://localhost:5000"}
          </span>{" "}
          &bull; See <span className="mono">Backend/README.md</span> for dataset and
          Wikipedia fallback setup.
        </footer>
      </main>
    </div>
  );
}
