"""Backward-compatible import surface; implementations live in focused packages."""

from xp_libs_analytics.queries.catalog import (
    QueryImplementation,
    RegisteredQueryCatalog,
    RegisteredQuerySpec,
    _source_fields,
    as_spec,
    catalog_entry,
    definition_digest,
    permitted,
    static_query_document,
)

__all__ = [
    "RegisteredQueryCatalog",
    "RegisteredQuerySpec",
    "QueryImplementation",
    "_source_fields",
    "as_spec",
    "static_query_document",
    "permitted",
    "definition_digest",
    "catalog_entry",
]
