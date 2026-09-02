from prometheus_client import Counter, Gauge, Histogram

ASK = Counter("lorekeeper_ask_total", "Questions answered", ["outcome", "mode"])
ASK_SECONDS = Histogram(
    "lorekeeper_ask_seconds",
    "Time to answer /ask",
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1),
)
SQL_TOOL = Counter("lorekeeper_sql_tool_total", "SQL tool invocations", ["status"])
INGEST = Counter("lorekeeper_ingest_total", "Sources ingested", ["source_type"])
CHUNKS = Gauge("lorekeeper_chunks", "Chunks in the index")
HTTP = Counter("lorekeeper_http_requests_total", "HTTP requests", ["route", "status"])
