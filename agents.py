import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from tavily import TavilyClient

load_dotenv()


def _setting(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value:
        return value

    import streamlit as st

    try:
        return str(st.secrets.get(name, default))
    except FileNotFoundError:
        return default


MODEL = _setting("NVIDIA_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")
DOMAINS = {
    "Geopolitics": "geopolitics international relations diplomacy conflict",
    "AI & Technology": "artificial intelligence technology news",
    "Global Economy & Business": "global economy markets business news",
}


def _clients() -> tuple[TavilyClient, OpenAI]:
    tavily_key = _setting("TAVILY_API_KEY")
    nvidia_key = _setting("NVIDIA_API_KEY")
    missing = [
        name
        for name, value in (
            ("TAVILY_API_KEY", tavily_key),
            ("NVIDIA_API_KEY", nvidia_key),
        )
        if not value or value.endswith("_here")
    ]
    if missing:
        raise RuntimeError(
            "Set valid " + " and ".join(missing) + " values in your .env file."
        )

    return (
        TavilyClient(api_key=tavily_key),
        OpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=nvidia_key,
        ),
    )


def search_topic(query: str, max_results: int = 4) -> list[dict[str, str]]:
    """Search the web and return normalized source records."""
    tavily, _ = _clients()
    response = tavily.search(query=query, max_results=max_results)
    return [
        {
            "title": str(result.get("title") or "Untitled source"),
            "url": str(result.get("url") or ""),
            "content": str(result.get("content") or ""),
        }
        for result in response.get("results", [])
    ]


def _complete(prompt: str) -> str:
    _, client = _clients()
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful research analyst. Use only the supplied "
                    "source text, do not invent facts, and cite claims with "
                    "the provided numbered source markers."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("The NVIDIA model returned an empty response.")
    return content.strip()


def run_agent(domain: str, topic: str, start: int = 1) -> dict[str, Any]:
    """Research one specialist domain and return its summary and sources."""
    if domain not in DOMAINS:
        raise ValueError(f"Unknown research domain: {domain}")
    query = f"{topic} {DOMAINS[domain]}"
    sources = search_topic(query)
    if not sources:
        raise RuntimeError(f"No sources were found for {domain}.")

    numbered_sources = []
    for number, source in enumerate(sources, start=start):
        source["number"] = number
        numbered_sources.append(
            f"[{number}] {source['title']}\nURL: {source['url']}\n"
            f"Retrieved text: {source['content']}"
        )

    summary = _complete(
        f"Research topic: {topic}\nSpecialist domain: {domain}\n\n"
        "Write exactly 4 concise bullet points. Every factual bullet must "
        "include one or more citations using the source numbers below. "
        "Stay strictly grounded in the retrieved text; state when the sources "
        "do not provide enough information.\n\n"
        + "\n\n".join(numbered_sources)
    )
    return {
        "domain": domain,
        "summary": summary,
        "sources": sources,
        "n_sources": len(sources),
    }


def coordinate(topic: str, outputs: list[dict[str, Any]]) -> str:
    """Synthesize specialist findings into the three requested report sections."""
    if not outputs:
        raise ValueError("At least one specialist output is required.")
    specialist_text = "\n\n".join(
        f"DOMAIN: {output['domain']}\n{output['summary']}"
        for output in outputs
    )
    return _complete(
        f"Topic: {topic}\n\nSpecialist findings:\n{specialist_text}\n\n"
        "Create a concise synthesis with exactly these section markers, in "
        "this order:\n"
        "###QUICK###\n3 key bullet points synthesizing the findings.\n"
        "###DETAILED###\nOne short paragraph per represented domain, labeled "
        "with its domain name, without repeating information.\n"
        "###CONFLICTS###\nDescribe any disagreements between source-backed "
        "specialist findings, or write exactly 'No conflicts found.' "
        "Do not infer disagreements that are not present."
    )


def split_report(text: str) -> dict[str, str]:
    """Extract quick, detailed, and conflicts sections from a report."""
    import re

    sections = re.split(
        r"###(QUICK|DETAILED|CONFLICTS)###",
        text,
        flags=re.IGNORECASE,
    )
    result = {"quick": "", "detailed": "", "conflicts": ""}
    for index in range(1, len(sections), 2):
        key = sections[index].lower()
        result[key] = re.sub(r"\s+", " ", sections[index + 1]).strip()
    return result
