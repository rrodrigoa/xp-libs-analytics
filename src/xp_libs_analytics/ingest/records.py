"""Pure bounded record admission and JSON-pointer projection utilities."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from xp_libs_analytics.errors import AnalyticsError
from xp_libs_analytics.policy import Limits


def pointer_tokens(path: str, max_depth: int = 12) -> list[str]:
    if not path.startswith("/") or re.search(r"~(?![01])", path):
        raise AnalyticsError("QUERY_INVALID_POINTER")
    tokens = path[1:].split("/")
    if len(tokens) > max_depth:
        raise AnalyticsError("QUERY_INVALID_POINTER")
    return [t.replace("~1", "/").replace("~0", "~") for t in tokens]


def kind(value: Any) -> str:
    return {
        type(None): "null",
        bool: "boolean",
        int: "integer",
        float: "float",
        str: "string",
        dict: "object",
        list: "array",
        datetime: "datetime",
    }[type(value)]


def reject_constant(_: str) -> Any:
    raise AnalyticsError("INPUT_INVALID_NUMBER")


def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AnalyticsError("INPUT_DUPLICATE_KEY")
        result[key] = value
    return result


def loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=pairs_hook, parse_constant=reject_constant)


def admit(data: Any, limits: Limits, *, ndjson: bool = False) -> tuple[list[dict[str, Any]], int]:
    if isinstance(data, bytes):
        if len(data) > limits.max_bytes:
            raise AnalyticsError("INPUT_BYTES_LIMIT")
        try:
            data = data.decode("utf-8")
        except UnicodeError:
            raise AnalyticsError("INPUT_INVALID_UTF8") from None
    if isinstance(data, str):
        try:
            if len(data.encode("utf-8")) > limits.max_bytes:
                raise AnalyticsError("INPUT_BYTES_LIMIT")
            if ndjson:
                data = [loads(line) for line in data.splitlines() if line.strip()]
            else:
                try:
                    data = loads(data)
                except json.JSONDecodeError as exc:
                    if exc.msg == "Extra data" and "\n" in data:
                        return admit(data, limits, ndjson=True)
                    raise
        except UnicodeError:
            raise AnalyticsError("INPUT_INVALID_UTF8") from None
        except (ValueError, RecursionError):
            raise AnalyticsError(
                "INPUT_INVALID_NDJSON" if ndjson else "INPUT_INVALID_JSON"
            ) from None
    if isinstance(data, Mapping):
        data = [data]
    if not isinstance(data, Iterable) or isinstance(data, (str, bytes)):
        raise AnalyticsError("INPUT_UNSUPPORTED_ROOT")
    fields: set[str] = set()
    record_units = [0]

    def check(value: Any, depth: int, path: str, ancestors: set[int]) -> Any:
        record_units[0] += len(value) if type(value) is str else 1
        if record_units[0] > limits.max_record_bytes:
            raise AnalyticsError("INPUT_RECORD_TOO_LARGE")
        if depth > limits.max_depth:
            raise AnalyticsError("INPUT_TOO_DEEP")
        if type(value) in (dict, list) or isinstance(value, Mapping):
            if id(value) in ancestors:
                raise AnalyticsError("INPUT_TOO_DEEP")
            chain = ancestors | {id(value)}
            if isinstance(value, Mapping):
                result = {}
                for k, v in value.items():
                    if type(k) is not str:
                        raise AnalyticsError("INPUT_UNSUPPORTED_ROOT")
                    p = path + "/" + k.replace("~", "~0").replace("/", "~1")
                    fields.add(p)
                    if len(fields) > limits.max_columns:
                        raise AnalyticsError("INPUT_TOO_WIDE")
                    result[k] = check(v, depth + 1, p, chain)
                return result
            return [check(v, depth + 1, path, chain) for v in value]
        if type(value) is float and not math.isfinite(value):
            raise AnalyticsError("INPUT_INVALID_NUMBER")
        if type(value) is int and not -(2**63) <= value < 2**63:
            raise AnalyticsError("INPUT_INVALID_NUMBER")
        if type(value) is str:
            try:
                value.encode("utf-8")
            except UnicodeError:
                raise AnalyticsError("INPUT_INVALID_UTF8") from None
        elif type(value) not in (int, float, bool, type(None)):
            raise AnalyticsError("INPUT_UNSUPPORTED_ROOT")
        return value

    rows: list[dict[str, Any]] = []
    total = 0
    for row in data:
        record_units[0] = 0
        if len(rows) >= limits.max_rows:
            raise AnalyticsError("INPUT_ROWS_LIMIT")
        if not isinstance(row, Mapping):
            raise AnalyticsError("INPUT_INVALID_NDJSON" if ndjson else "INPUT_UNSUPPORTED_ROOT")
        copied = check(row, 0, "", set())
        size = len(json.dumps(copied, ensure_ascii=False, allow_nan=False).encode("utf-8"))
        if size > limits.max_record_bytes:
            raise AnalyticsError("INPUT_RECORD_TOO_LARGE")
        total += size
        if total > limits.max_bytes:
            raise AnalyticsError("INPUT_BYTES_LIMIT")
        rows.append(copied)
    return rows, total


def flatten(record: dict[str, Any], path: str = "") -> dict[str, Any]:
    result = {}
    for key, value in record.items():
        p = path + "/" + key.replace("~", "~0").replace("/", "~1")
        result[p] = value
        if isinstance(value, dict):
            result.update(flatten(value, p))
    return result
