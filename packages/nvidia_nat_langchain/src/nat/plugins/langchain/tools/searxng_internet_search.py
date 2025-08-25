# searxng_internet_search.py
from typing import List
from typing import Optional

import httpx
from pydantic import BaseModel
from pydantic import Field

from nat.builder.builder import Builder
from nat.builder.function_info import FunctionInfo
from nat.cli.register_workflow import register_function
from nat.data_models.function import FunctionBaseConfig


class SearxngSearchConfig(FunctionBaseConfig, name="searxng_internet_search"):
    searx_host: str = Field(..., description="Base URL, e.g. https://xng.kopadg.com/")
    engines: Optional[List[str]] = Field(None, description="Optional engine allowlist")
    categories: Optional[List[str]] = Field(None, description="news, general, it, science, etc.")
    language: Optional[str] = Field(None, description="e.g. en, en-US")
    time_range: Optional[str] = Field(None, description="d,w,m,y")
    safesearch: int = Field(0, ge=0, le=2)
    k: int = Field(5, ge=1, le=50)
    timeout: float = Field(12.0)
    verify_ssl: bool = Field(True)


class SearxInput(BaseModel):
    query: str = Field(..., description="Search query")


class SearxResult(BaseModel):
    title: Optional[str] = None
    url: Optional[str] = None
    snippet: Optional[str] = None
    engine: Optional[str] = None


class SearxOutput(BaseModel):
    query: str
    results: List[SearxResult]


@register_function(config_type=SearxngSearchConfig)
async def searxng_internet_search(config: SearxngSearchConfig, builder: Builder):
    """
    Internet search via SearXNG JSON API. Returns top-k results with title/url/snippet/engine.
    """

    async def _run(inp: SearxInput) -> SearxOutput:
        lang = (config.language or "en").strip() or "en"
        params = {
            "q": inp.query,
            "format": "json",
            "language": lang,
            "safesearch": int(config.safesearch),
        }
        if config.time_range:
            params["time_range"] = config.time_range

        if config.engines:
            params["engines"] = ",".join([e for e in config.engines if e])

        if config.categories:
            params["categories"] = ",".join([c for c in config.categories if c])

        # strip Nones/empties just in case
        params = {k: v for k, v in params.items() if v not in (None, "", [])}

        headers = {
            "User-Agent": "aiq-searxng/1.0",
            "Accept": "application/json",
            "Accept-Language": lang,
        }

        url = config.searx_host.rstrip("/") + "/search"

        async with httpx.AsyncClient(timeout=config.timeout, verify=config.verify_ssl) as client:
            r = await client.get(url, params=params, headers=headers)
            r.raise_for_status()
            data = r.json()

        raw = data.get("results", [])[:config.k]
        results = [
            SearxResult(
                title=it.get("title"),
                url=it.get("url"),
                snippet=it.get("content"),
                engine=it.get("engine"),
            ) for it in raw
        ]
        return SearxOutput(query=inp.query, results=results)

    yield FunctionInfo.from_fn(
        _run,
        input_schema=SearxInput,
        description="Query SearXNG meta-search and return top-k results as JSON.",
    )
