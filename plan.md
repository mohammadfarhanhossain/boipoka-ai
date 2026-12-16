# Boipoka AI Development Plan

Boipoka AI is the consumer-facing AI bookstore: book discovery, grounded salesman chat, multi-store price comparison, and assisted purchase placement.

## Product goals

- Understand Bangla/Banglish book requests.
- Find desired books using catalogue search and AI retrieval.
- Compare current prices and availability across stores.
- Explain author, genre, edition, reviews, and related information with sources.
- Let the user choose a store and place an order or COD request.

## Parallel implementation tracks

### Track A — Core customer journey

- Search → compare → discuss with salesman → choose store → order.
- Keep merchant portal and analytics hidden from the customer experience for now.
- Improve result cards, source links, availability, and failure states.

### Track B — AI agent and RAG

- Intent detection for search, recommendation, comparison, and order actions.
- Ground responses in catalogue/price/review data.
- Tool calling with safe confirmation before order placement.
- Conversation memory and Bengali/Banglish handling.

### Track C — Catalogue and price data engineering

- Raw source ingestion from APIs and permitted web sources.
- Normalize books, authors, ISBNs, stores, prices, stock, and timestamps.
- Deduplicate and entity-match editions.
- Keep price history and freshness metadata.

### Track D — Reliable operations

- Scheduled ETL/ELT jobs, retries, rate limits, and source health.
- SQLite-to-Postgres migration path when scale requires it.
- Logs, metrics, alerts, and reproducible local setup.

## Working order

1. Customer journey and core search/comparison.
2. Agent tools and grounded response quality.
3. Catalogue normalization and price freshness.
4. Safe order placement and confirmation.
5. Scheduled pipelines, observability, deployment, and scale.

## Book identity, images, and fast price comparison

The customer flow should be:

1. Search the local catalogue first and return a unique canonical book/edition immediately.
2. Show the lowest stored price, source store, stock state, cover image, and `last_updated` time.
3. Start live comparison in the background and stream each store result to the page.
4. Reconcile live results into canonical book and price-history records without duplicates.
5. Let the AI agent use only catalogue/price records returned by tools, with source links and freshness.

Recommended data model: `books` (canonical work), `book_editions` (ISBN/format/publisher), `book_sources` (store URL/product ID/image), `book_prices` (current price/stock/fetched_at), and append-only `price_history`.

Deduplicate by ISBN when available; otherwise use normalized title + author + publisher and keep format/ISBN variants separate. Rokomari/Wafilife images should come from permitted feeds, APIs, affiliate data, or publicly allowed URLs; do not copy protected site code or assets blindly.

Performance targets:

- local catalogue response under 300 ms on the development machine;
- first visible result from database/cache, never waiting for all stores;
- live comparison with strict per-store timeouts, bounded concurrency, and SSE updates;
- stale-while-revalidate cache for popular searches;
- lazy-load covers and fetch detailed comparison when a user opens a book.

The current code already has local search plus two-tier SSE. Next implementation work is to persist normalized source/price records, attach freshness timestamps, and move expensive network work out of the initial page request.
