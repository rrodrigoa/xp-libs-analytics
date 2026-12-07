"""Read-only, allowlisted packaged skill and query-language MCP resources."""

from __future__ import annotations

import json
from importlib.resources import files
from importlib.resources.abc import Traversable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastmcp import FastMCP


def register_resources(server: FastMCP) -> None:
    bundle = files("xp_libs_analytics").joinpath("skills/generic-analytics")
    # Editable installs have resources at the repository root; wheels bundle them.
    if not bundle.joinpath("SKILL.md").is_file():
        from pathlib import Path

        bundle = Path(__file__).resolve().parents[3] / "skills/generic-analytics"
        examples: Traversable = Path(__file__).resolve().parents[3] / "examples/queries"
    else:
        examples = bundle.joinpath("examples/queries")

    @server.resource("analytics://skill/generic-analytics")
    def skill() -> str:
        return bundle.joinpath("SKILL.md").read_text(encoding="utf-8")

    @server.resource("analytics://query-language/v1")
    def language() -> str:
        full = bundle.joinpath("references/query-language-full.md")
        if full.is_file():
            return full.read_text(encoding="utf-8")
        from pathlib import Path

        return (Path(__file__).resolve().parents[3] / "docs/query-language.md").read_text(
            encoding="utf-8"
        )

    allowlist = {p.name: p for p in examples.iterdir() if p.name.endswith(".yaml")}

    @server.resource("analytics://examples/index")
    def example_index() -> str:
        return json.dumps(sorted(allowlist))

    @server.resource("analytics://string-matching/v1")
    def matching_language() -> str:
        full = bundle.joinpath("references/string-matching-full.md")
        if full.is_file():
            return full.read_text(encoding="utf-8")
        from pathlib import Path

        return (Path(__file__).resolve().parents[3] / "docs/string-matching.md").read_text(
            encoding="utf-8"
        )

    for name, path in allowlist.items():

        def register_example(name: str, text: str) -> None:
            @server.resource("analytics://examples/" + name)
            def example() -> str:
                return text

        register_example(name, path.read_text(encoding="utf-8"))
