import { useEffect, useRef, useState } from "react";
import { Loader2, Mic, Search, X } from "lucide-react";

import { suggest } from "@/lib/searchApi";
import { cn } from "@/lib/utils";

interface SearchBarProps {
  value: string;
  onChange: (v: string) => void;
  onSubmit: (v: string) => void;
  loading?: boolean;
  autoFocus?: boolean;
  size?: "hero" | "compact";
}

type SpeechRec = typeof window extends { webkitSpeechRecognition: infer T } ? T : any;

export function SearchBar({
  value,
  onChange,
  onSubmit,
  loading,
  autoFocus,
  size = "hero",
}: SearchBarProps) {
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(-1);
  const [listening, setListening] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounceRef = useRef<number | null>(null);

  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);

    if (!value.trim()) {
      setSuggestions([]);
      return;
    }

    debounceRef.current = window.setTimeout(async () => {
      try {
        const res = await suggest(value.trim().split(/\s+/).pop() || "");
        setSuggestions(res || []);
        setActiveIdx(-1);
      } catch {
        setSuggestions([]);
      }
    }, 120);

    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [value]);

  useEffect(() => {
    if (autoFocus) inputRef.current?.focus();
  }, [autoFocus]);

  const acceptSuggestion = (suggestion: string) => {
    const parts = value.split(/\s+/);
    parts[parts.length - 1] = suggestion;
    const next = parts.join(" ");
    onChange(next);
    setOpen(false);
    onSubmit(next);
  };

  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!open || suggestions?.length === 0) {
      if (e.key === "Enter") onSubmit(value);
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIdx((i) => Math.min(i + 1, (suggestions?.length || 0) - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIdx((i) => Math.max(i - 1, -1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIdx >= 0 && suggestions?.length > 0) {
        acceptSuggestion(suggestions[activeIdx]);
      } else {
        onSubmit(value);
      }
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  const startVoice = () => {
    const SR =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SR) {
      alert("Voice search not supported in this browser.");
      return;
    }

    const rec: any = new SR();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;

    rec.onstart = () => setListening(true);
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);

    rec.onresult = (ev: any) => {
      const transcript = ev.results[0][0].transcript;
      onChange(transcript);
      onSubmit(transcript);
    };

    rec.start();
  };

  return (
    <div className="relative w-full">
      <div
        className={cn(
          "search-shell flex items-center gap-3 rounded-full border border-hairline bg-surface-elevated",
          size === "hero" ? "px-5 py-4" : "px-4 py-2.5",
        )}
      >
        <Search
          className={cn(
            "shrink-0 text-muted-foreground",
            size === "hero" ? "h-5 w-5" : "h-4 w-4",
          )}
        />

        <input
          ref={inputRef}
          value={value}
          onChange={(e) => {
            onChange(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKey}
          placeholder="Search history, science, sports, health, technology..."
          className={cn(
            "flex-1 bg-transparent outline-none placeholder:text-muted-foreground",
            size === "hero" ? "text-lg" : "text-sm",
          )}
          aria-label="Search query"
        />

        {value && (
          <button
            onClick={() => onChange("")}
            className="rounded-full p-1 text-muted-foreground hover:bg-surface"
            aria-label="Clear"
            type="button"
          >
            <X className="h-4 w-4" />
          </button>
        )}

        <button
          onClick={startVoice}
          className={cn(
            "rounded-full p-2 transition-colors",
            listening
              ? "bg-brand text-brand-foreground"
              : "text-muted-foreground hover:bg-surface",
          )}
          aria-label="Voice search"
          type="button"
        >
          <Mic className="h-4 w-4" />
        </button>

        {loading && <Loader2 className="h-4 w-4 animate-spin text-brand" />}
      </div>

      {open && suggestions?.length > 0 && (
        <ul className="absolute left-0 right-0 top-[calc(100%+6px)] z-30 overflow-hidden rounded-2xl border border-hairline bg-surface-elevated shadow-lg">
          {suggestions.map((suggestion, i) => (
            <li
              key={suggestion}
              onMouseDown={(e) => {
                e.preventDefault();
                acceptSuggestion(suggestion);
              }}
              onMouseEnter={() => setActiveIdx(i)}
              className={cn(
                "flex cursor-pointer items-center gap-3 px-5 py-2.5 text-sm",
                i === activeIdx ? "bg-brand-muted" : "hover:bg-surface",
              )}
            >
              <Search className="h-3.5 w-3.5 text-muted-foreground" />
              <span className="mono">{suggestion}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
