"""Console entry point for standalone stdio MCP use."""

from __future__ import annotations

import argparse
import json

from xp_libs_analytics.errors import AnalyticsError

from .factory import create_server


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bounded YAML analytics MCP (stdio; authority inherited from launcher)"
    )
    parser.add_argument(
        "--allow-uploads", action="store_true", help="Enable bounded local JSON uploads"
    )
    args = parser.parse_args()
    try:
        server = create_server(uploads=args.allow_uploads)
    except ImportError:
        raise SystemExit(json.dumps(AnalyticsError("MCP_UNAVAILABLE").envelope())) from None
    server.run(transport="stdio", show_banner=False)
