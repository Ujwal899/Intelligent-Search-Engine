import axios from "axios";

const BASE_URL =
  (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:5000";

export const api = axios.create({
  baseURL: BASE_URL,
  timeout: 8000,
});

export interface SearchHit {
  id: number | string;
  title: string;
  snippet: string;
  score: number;
  matched_terms?: string[];
  source?: "local" | "wikipedia";
  url?: string | null;
  category?: string | null;
}

export interface SourceSummary {
  local_results: number;
  fallback_results: number;
  used_fallback: boolean;
  fallback_available: boolean;
  fallback_provider: "wikipedia";
  threshold?: number;
}

export interface SearchResponse {
  query: string;
  mode?: "ranked" | "boolean" | "phrase";
  corrected?: string | null;
  total: number;
  took_ms: number;
  results: SearchHit[];
  source_summary?: SourceSummary;
  warning?: string;
}

export interface SuggestResponse {
  prefix: string;
  suggestions: string[];
}

export async function search(params: {
  q: string;
  k?: number;
  mode?: "ranked" | "boolean" | "phrase";
}) {
  const { data } = await api.get<SearchResponse>("/search", { params });
  return data;
}

export async function suggest(prefix: string, limit = 8) {
  try {
    const { data } = await api.get<SuggestResponse>("/suggest", {
      params: { q: prefix, limit },
    });

    return data.suggestions || [];
  } catch (error) {
    console.error(error);
    return [];
  }
}

export async function indexDocument(doc: {
  title: string;
  content: string;
  keywords?: string[];
}) {
  const { data } = await api.post("/index", doc);
  return data as { id: number; ok: boolean };
}
