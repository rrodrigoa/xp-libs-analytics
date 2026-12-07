"""MCP server factory and stdio entry point."""

from .cli import main
from .factory import _copy_registered_queries, _valid_query_key, create_server

__all__ = ["create_server", "main", "_copy_registered_queries", "_valid_query_key"]

if __name__ == "__main__":
    main()
