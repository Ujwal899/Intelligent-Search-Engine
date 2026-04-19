# Backend Search Setup

This backend now uses a local JSON dataset first and can optionally fall back to Wikipedia when the local dataset does not return enough results.

## Files

- `Backend/app.py`: Flask API and search pipeline
- `Backend/data/documents.json`: local dataset
- `Backend/.env.example`: configuration template

## Run

```powershell
cd Backend
python app.py
```

## Local-first search

The `/search` route works like this:

1. Search the local dataset in `Backend/data/documents.json`
2. If the local result count is below `LOCAL_RESULT_THRESHOLD`, try Wikipedia fallback
3. Merge the results and return source metadata to the frontend

## Add more local content

You can scale the local index in two simple ways:

- Replace `Backend/data/documents.json` with a larger JSON file using the same shape
- `POST` to `/index` with `title`, `content`, and optional `keywords`, `category`, or `url`

Each document should look like this:

```json
{
  "id": 41,
  "title": "Example Topic",
  "category": "general",
  "keywords": ["keyword one", "keyword two"],
  "content": "Short factual content for search matching."
}
```

## Wikipedia fallback

Wikipedia fallback is enabled by default and does not require an API key.

```env
ENABLE_WIKIPEDIA_FALLBACK=true
WIKIPEDIA_TIMEOUT_SECONDS=5
WIKIPEDIA_API_URL=https://en.wikipedia.org/w/api.php
```

If you want to disable it, set:

```env
ENABLE_WIKIPEDIA_FALLBACK=false
```

Wikipedia fallback is only used when the local dataset is not strong enough for a query.
