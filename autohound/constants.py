# AutoHound © 2026 Gordon Prescott

"""
Constants and configuration values for AutoHound.

All magic numbers and hardcoded limits are centralized here for easy tuning.
"""

# Ingestor limits
# Maximum size of a single JSON export file to load into memory, in bytes.
# Real BloodHound exports from large domains can be large but not unbounded;
# this guards against memory exhaustion from a corrupt or hostile file.
MAX_INGEST_FILE_BYTES = 500 * 1024 * 1024  # 500 MB

# Serializer limits
MAX_PRIORITY_NODES = 50
MAX_ALL_NODES = 200
MAX_EDGE_DESCRIPTIONS = 100
MAX_INBOUND_EDGES_DISPLAY = 10
DEFAULT_MAX_CHUNK_SIZE = 100_000

# Neo4j limits
NEO4J_EDGE_BATCH_LIMIT = 10_000

# LLM limits
LLM_MAX_TOKENS = 8192
LLM_MAX_CONTEXT_CHARS = 80_000
LLM_GRAPH_CONTEXT_TRUNCATION = 5000

# LLM model / reasoning configuration
# Default model used when none is specified and auto-detection cannot reach the API.
# Uses an undated alias so it tracks the current release without code changes.
DEFAULT_MODEL = "claude-opus-5-5"
# Reasoning effort (output_config.effort) per pass. Discovery benefits from more
# exploration; enrichment is more mechanical. One of: low|medium|high|xhigh|max.
DISCOVERY_EFFORT = "high"
ENRICHMENT_EFFORT = "medium"
# HTTP timeout (seconds) for LLM API calls (local models can be slow).
LLM_API_TIMEOUT = 600.0

# Report limits
MAX_HVT_IN_REPORT = 20
MAX_PATHS_IN_SUMMARY = 3
