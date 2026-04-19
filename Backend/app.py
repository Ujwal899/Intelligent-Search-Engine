from __future__ import annotations

import html
import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
DEFAULT_DATASET_PATH = BASE_DIR / "data" / "documents.json"
TOKEN_RE = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)?", re.IGNORECASE)
BOOLEAN_TOKEN_RE = re.compile(r"\(|\)|AND|OR|NOT|[a-z0-9]+(?:['-][a-z0-9]+)?", re.IGNORECASE)
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}


def load_env_file() -> None:
    if not ENV_PATH.exists():
        return

    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


load_env_file()


def resolve_dataset_path() -> Path:
    configured = os.getenv("DATASET_PATH")
    if not configured:
        return DEFAULT_DATASET_PATH

    candidate = Path(configured)
    if candidate.is_absolute():
        return candidate

    return (BASE_DIR / candidate).resolve()


DATASET_PATH = resolve_dataset_path()
DEFAULT_TOP_K = min(max(int(os.getenv("DEFAULT_TOP_K", "10")), 1), 20)
LOCAL_RESULT_THRESHOLD = max(int(os.getenv("LOCAL_RESULT_THRESHOLD", "3")), 1)
WIKIPEDIA_TIMEOUT_SECONDS = max(float(os.getenv("WIKIPEDIA_TIMEOUT_SECONDS", "5")), 1.0)
WIKIPEDIA_API_URL = os.getenv("WIKIPEDIA_API_URL", "https://en.wikipedia.org/w/api.php").strip()
ENABLE_WIKIPEDIA_FALLBACK = os.getenv("ENABLE_WIKIPEDIA_FALLBACK", "true").strip().lower() not in {
    "0",
    "false",
    "no",
}


def normalize_text(value: str) -> str:
    return " ".join(value.lower().split())


def strip_html(value: str) -> str:
    without_tags = re.sub(r"<[^>]+>", "", value or "")
    return " ".join(html.unescape(without_tags).split())


def tokenize(text: str, keep_stop_words: bool = False) -> list[str]:
    tokens = [match.group(0).lower() for match in TOKEN_RE.finditer(text or "")]
    if keep_stop_words:
        return tokens
    return [token for token in tokens if token not in STOP_WORDS]


def normalize_keywords(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def normalize_document(raw_doc: dict[str, Any], fallback_id: int) -> dict[str, Any] | None:
    title = str(raw_doc.get("title", "")).strip()
    content = str(raw_doc.get("content", "")).strip()
    if not title or not content:
        return None

    raw_id = raw_doc.get("id", fallback_id)
    if isinstance(raw_id, str) and raw_id.isdigit():
        raw_id = int(raw_id)
    elif not isinstance(raw_id, (int, str)):
        raw_id = fallback_id

    return {
        "id": raw_id,
        "title": title,
        "content": content,
        "keywords": normalize_keywords(raw_doc.get("keywords")),
        "category": str(raw_doc.get("category", "")).strip() or None,
        "url": str(raw_doc.get("url", "")).strip() or None,
    }


def load_documents() -> list[dict[str, Any]]:
    if not DATASET_PATH.exists():
        return []

    try:
        raw_data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    if isinstance(raw_data, dict):
        raw_documents = raw_data.get("documents", [])
    else:
        raw_documents = raw_data

    documents: list[dict[str, Any]] = []
    for index, raw_doc in enumerate(raw_documents, start=1):
        if not isinstance(raw_doc, dict):
            continue
        normalized = normalize_document(raw_doc, index)
        if normalized:
            documents.append(normalized)

    return documents


def save_documents(documents: list[dict[str, Any]]) -> None:
    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "documents": [
            {
                "id": doc["id"],
                "title": doc["title"],
                "content": doc["content"],
                "keywords": doc.get("keywords", []),
                "category": doc.get("category"),
                "url": doc.get("url"),
            }
            for doc in documents
        ]
    }
    DATASET_PATH.write_text(
        json.dumps(payload, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )


documents = load_documents()


def next_document_id() -> int:
    numeric_ids = [doc["id"] for doc in documents if isinstance(doc.get("id"), int)]
    return (max(numeric_ids) + 1) if numeric_ids else 1


def document_search_blob(doc: dict[str, Any]) -> str:
    parts = [doc["title"], doc["content"], " ".join(doc.get("keywords", []))]
    category = doc.get("category")
    if category:
        parts.append(category)
    return normalize_text(" ".join(parts))


def document_token_set(doc: dict[str, Any]) -> set[str]:
    return set(tokenize(document_search_blob(doc), keep_stop_words=True))


def build_snippet(text: str, matched_terms: list[str], query: str, max_len: int = 180) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_len:
        return cleaned

    needle = next((term for term in matched_terms if term), "") or query.strip().lower()
    lowered = cleaned.lower()
    index = lowered.find(needle.lower()) if needle else -1

    if index < 0:
        snippet = cleaned[: max_len - 3].rstrip()
        return f"{snippet}..."

    start = max(index - 55, 0)
    end = min(start + max_len, len(cleaned))
    snippet = cleaned[start:end].strip()
    if start > 0:
        snippet = f"...{snippet}"
    if end < len(cleaned):
        snippet = f"{snippet}..."
    return snippet


def rank_document(doc: dict[str, Any], query: str, query_terms: list[str]) -> dict[str, Any] | None:
    full_query = normalize_text(query)
    title = normalize_text(doc["title"])
    content = normalize_text(doc["content"])
    keywords_text = normalize_text(" ".join(doc.get("keywords", [])))
    category = normalize_text(doc.get("category") or "")
    title_tokens = set(tokenize(doc["title"], keep_stop_words=True))
    content_tokens = set(tokenize(doc["content"], keep_stop_words=True))
    keyword_tokens = set(tokenize(" ".join(doc.get("keywords", [])), keep_stop_words=True))
    category_tokens = set(tokenize(doc.get("category") or "", keep_stop_words=True))

    matched_terms: list[str] = []
    score = 0.0

    if full_query and full_query in title:
        score += 5.5
    if full_query and full_query in content:
        score += 3.0
    if full_query and full_query in keywords_text:
        score += 2.5

    for term in query_terms:
        term_score = 0.0
        if term in title_tokens:
            term_score += 2.2
        if term in keyword_tokens:
            term_score += 1.8
        if term in content_tokens:
            term_score += 1.0
        if category and term in category_tokens:
            term_score += 0.8
        if term_score > 0:
            matched_terms.append(term)
            score += term_score

    overlap_ratio = (len(matched_terms) / len(query_terms)) if query_terms else 0.0
    score += overlap_ratio * 2.5

    if score <= 0:
        return None

    return {
        "doc": doc,
        "raw_score": score,
        "matched_terms": matched_terms,
        "snippet": build_snippet(doc["content"], matched_terms, query),
    }


def boolean_tokens(query: str) -> list[str]:
    return BOOLEAN_TOKEN_RE.findall(query or "")


def doc_contains_term(doc: dict[str, Any], term: str) -> bool:
    if not term:
        return False

    lowered_term = term.lower()
    return lowered_term in document_token_set(doc)


def to_rpn(query: str) -> list[str] | None:
    tokens = boolean_tokens(query)
    if not tokens:
        return None

    precedence = {"OR": 1, "AND": 2, "NOT": 3}
    output: list[str] = []
    operators: list[str] = []

    for token in tokens:
        upper = token.upper()
        if upper in precedence:
            while operators and operators[-1] != "(" and precedence.get(operators[-1], 0) >= precedence[upper]:
                output.append(operators.pop())
            operators.append(upper)
        elif token == "(":
            operators.append(token)
        elif token == ")":
            while operators and operators[-1] != "(":
                output.append(operators.pop())
            if not operators:
                return None
            operators.pop()
        else:
            output.append(token.lower())

    while operators:
        operator = operators.pop()
        if operator == "(":
            return None
        output.append(operator)

    return output


def evaluate_boolean_query(doc: dict[str, Any], query: str) -> tuple[bool, list[str]]:
    rpn = to_rpn(query)
    if not rpn:
        query_terms = tokenize(query)
        matched = [term for term in query_terms if doc_contains_term(doc, term)]
        return (len(matched) == len(query_terms), matched)

    stack: list[bool] = []
    positive_terms: list[str] = []

    for token in rpn:
        if token == "NOT":
            if not stack:
                return False, []
            stack.append(not stack.pop())
            continue

        if token in {"AND", "OR"}:
            if len(stack) < 2:
                return False, []
            right = stack.pop()
            left = stack.pop()
            stack.append(left and right if token == "AND" else left or right)
            continue

        contains = doc_contains_term(doc, token)
        stack.append(contains)
        if contains:
            positive_terms.append(token)

    if len(stack) != 1:
        return False, []

    return stack[0], sorted(set(positive_terms))


def search_local_documents(query: str, mode: str, limit: int) -> list[dict[str, Any]]:
    query = query.strip()
    if not query:
        return []

    mode = (mode or "ranked").lower()
    query_terms = tokenize(query)
    if not query_terms and mode != "phrase":
        query_terms = tokenize(query, keep_stop_words=True)

    ranked_hits: list[dict[str, Any]] = []

    for doc in documents:
        if mode == "phrase":
            blob = document_search_blob(doc)
            lowered_query = normalize_text(query)
            if lowered_query not in blob:
                continue
            matched_terms = tokenize(query, keep_stop_words=True)
            ranked_hits.append(
                {
                    "doc": doc,
                    "raw_score": 4.0 + len(matched_terms),
                    "matched_terms": matched_terms,
                    "snippet": build_snippet(doc["content"], matched_terms, query),
                }
            )
            continue

        if mode == "boolean":
            matched, matched_terms = evaluate_boolean_query(doc, query)
            if not matched:
                continue
            ranked_hits.append(
                {
                    "doc": doc,
                    "raw_score": 3.0 + len(matched_terms),
                    "matched_terms": matched_terms,
                    "snippet": build_snippet(doc["content"], matched_terms, query),
                }
            )
            continue

        ranked = rank_document(doc, query, query_terms)
        if ranked:
            ranked_hits.append(ranked)

    ranked_hits.sort(key=lambda item: item["raw_score"], reverse=True)
    top_hits = ranked_hits[:limit]
    max_score = top_hits[0]["raw_score"] if top_hits else 1.0

    results: list[dict[str, Any]] = []
    for item in top_hits:
        doc = item["doc"]
        results.append(
            {
                "id": doc["id"],
                "title": doc["title"],
                "snippet": item["snippet"],
                "score": round(item["raw_score"] / max_score, 3),
                "matched_terms": item["matched_terms"],
                "source": "local",
                "url": doc.get("url"),
                "category": doc.get("category"),
            }
        )

    return results


def wikipedia_search_available() -> bool:
    return ENABLE_WIKIPEDIA_FALLBACK and bool(WIKIPEDIA_API_URL)


def wikipedia_page_url(title: str) -> str:
    return f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"


def wikipedia_fallback_search(query: str, limit: int) -> tuple[list[dict[str, Any]], str | None]:
    if not wikipedia_search_available() or limit <= 0:
        return [], None

    search_params = urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": min(limit, 10),
            "utf8": 1,
            "format": "json",
        }
    )
    search_url = f"{WIKIPEDIA_API_URL}?{search_params}"
    request_obj = Request(search_url, headers={"User-Agent": "IntelliSearch/1.0"})

    try:
        with urlopen(request_obj, timeout=WIKIPEDIA_TIMEOUT_SECONDS) as response:
            search_payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        return [], f"Wikipedia fallback returned HTTP {exc.code}."
    except URLError:
        return [], "Wikipedia fallback could not be reached from the backend."
    except json.JSONDecodeError:
        return [], "Wikipedia fallback returned invalid JSON."

    search_items = (search_payload.get("query") or {}).get("search") or []
    if not search_items:
        return [], None

    page_ids = [str(item.get("pageid")) for item in search_items if item.get("pageid")]
    page_details: dict[str, dict[str, Any]] = {}

    if page_ids:
        details_params = urlencode(
            {
                "action": "query",
                "prop": "extracts|info",
                "pageids": "|".join(page_ids),
                "exintro": 1,
                "explaintext": 1,
                "inprop": "url",
                "format": "json",
            }
        )
        details_url = f"{WIKIPEDIA_API_URL}?{details_params}"
        details_request = Request(details_url, headers={"User-Agent": "IntelliSearch/1.0"})

        try:
            with urlopen(details_request, timeout=WIKIPEDIA_TIMEOUT_SECONDS) as response:
                details_payload = json.loads(response.read().decode("utf-8"))
            page_details = (details_payload.get("query") or {}).get("pages") or {}
        except (HTTPError, URLError, json.JSONDecodeError):
            page_details = {}

    results: list[dict[str, Any]] = []
    matched_terms = tokenize(query)

    for index, item in enumerate(search_items, start=1):
        title = str(item.get("title", "")).strip()
        page_id = str(item.get("pageid", "")).strip()
        if not title:
            continue

        details = page_details.get(page_id, {}) if page_id else {}
        search_snippet = strip_html(str(item.get("snippet", "")))
        extract = " ".join(str(details.get("extract", "")).split())
        snippet = build_snippet(extract or search_snippet, matched_terms, query)
        article_url = str(details.get("fullurl", "")).strip() or wikipedia_page_url(title)

        results.append(
            {
                "id": f"wikipedia-{page_id or index}",
                "title": title,
                "snippet": snippet,
                "score": round(max(0.15, 0.45 - (index - 1) * 0.03), 3),
                "matched_terms": matched_terms,
                "source": "wikipedia",
                "url": article_url,
                "category": "wikipedia",
            }
        )

    return results, None


@app.route("/health")
def health() -> Any:
    return jsonify(
        {
            "ok": True,
            "documents": len(documents),
            "dataset_path": str(DATASET_PATH),
            "fallback_provider": "wikipedia",
            "fallback_enabled": wikipedia_search_available(),
        }
    )


@app.route("/search")
def search() -> Any:
    started_at = time.perf_counter()
    query = request.args.get("q", "").strip()
    mode = request.args.get("mode", "ranked").strip().lower()

    try:
        top_k = min(max(int(request.args.get("k", DEFAULT_TOP_K)), 1), 20)
    except ValueError:
        top_k = DEFAULT_TOP_K

    if not query:
        return jsonify(
            {
                "query": "",
                "mode": mode,
                "total": 0,
                "took_ms": 0.0,
                "results": [],
                "source_summary": {
                    "local_results": 0,
                    "fallback_results": 0,
                    "used_fallback": False,
                    "fallback_available": wikipedia_search_available(),
                    "fallback_provider": "wikipedia",
                },
            }
        )

    local_results = search_local_documents(query, mode, top_k)
    remaining = max(top_k - len(local_results), 0)
    fallback_results: list[dict[str, Any]] = []
    warning: str | None = None

    should_try_fallback = remaining > 0 and len(local_results) < LOCAL_RESULT_THRESHOLD
    if should_try_fallback and wikipedia_search_available():
        fallback_results, warning = wikipedia_fallback_search(query, remaining)

    results = (local_results + fallback_results)[:top_k]
    took_ms = round((time.perf_counter() - started_at) * 1000, 2)

    response = {
        "query": query,
        "mode": mode,
        "total": len(results),
        "took_ms": took_ms,
        "results": results,
        "source_summary": {
            "local_results": len(local_results),
            "fallback_results": len(fallback_results),
            "used_fallback": bool(fallback_results),
            "fallback_available": wikipedia_search_available(),
            "fallback_provider": "wikipedia",
            "threshold": LOCAL_RESULT_THRESHOLD,
        },
    }

    if warning:
        response["warning"] = warning

    return jsonify(response)


@app.route("/suggest")
def suggest() -> Any:
    prefix = request.args.get("q", "").strip().lower()

    try:
        limit = min(max(int(request.args.get("limit", "8")), 1), 12)
    except ValueError:
        limit = 8

    if not prefix:
        return jsonify({"prefix": prefix, "suggestions": []})

    suggestions: list[str] = []
    seen: set[str] = set()

    for doc in documents:
        candidates = [doc["title"], *doc.get("keywords", [])]
        for candidate in candidates:
            if not candidate:
                continue
            normalized_candidate = candidate.strip()
            candidate_lower = normalized_candidate.lower()
            word_match = any(word.startswith(prefix) for word in tokenize(normalized_candidate, keep_stop_words=True))
            if not (candidate_lower.startswith(prefix) or word_match):
                continue
            if normalized_candidate.lower() in seen:
                continue
            seen.add(normalized_candidate.lower())
            suggestions.append(normalized_candidate)
            if len(suggestions) >= limit:
                return jsonify({"prefix": prefix, "suggestions": suggestions})

    return jsonify({"prefix": prefix, "suggestions": suggestions})


@app.route("/index", methods=["POST"])
def index_document() -> Any:
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"ok": False, "error": "Invalid JSON payload."}), 400

    normalized = normalize_document(payload, next_document_id())
    if not normalized:
        return jsonify({"ok": False, "error": "Both title and content are required."}), 400

    normalized["id"] = next_document_id()
    documents.append(normalized)
    save_documents(documents)

    return jsonify({"ok": True, "id": normalized["id"]}), 201


if __name__ == "__main__":
    app.run(debug=True)
