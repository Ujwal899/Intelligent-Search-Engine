import React from "react";

// Highlight all occurrences of `terms` (case-insensitive, whole-ish word) in `text`.
export function highlight(text: string, terms?: string[]): React.ReactNode {
  if (!terms || !terms.length || !text) return text;
  const cleaned = terms
    .filter(Boolean)
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .filter((t) => t.length > 0);
  if (!cleaned.length) return text;

  const re = new RegExp(`(${cleaned.join("|")})`, "gi");
  const parts = text.split(re);
  return parts.map((part, i) =>
    re.test(part) ? (
      <mark className="kw" key={i}>
        {part}
      </mark>
    ) : (
      <React.Fragment key={i}>{part}</React.Fragment>
    ),
  );
}
