from __future__ import annotations

import html as html_lib
from typing import List
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.schemas import CrawledDocument, LinkCandidate


REQUEST_HEADERS = {
    "user-agent": "ResearchWebAgent/0.1 (+https://local.agent) Mozilla/5.0",
}


def html_to_markdownish(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    blocks: List[str] = []
    for element in soup.find_all(["h1", "h2", "h3", "p", "li", "th", "td"]):
        text = " ".join(html_lib.unescape(element.get_text(" ")).split())
        if text:
            blocks.append(text)
    return "\n\n".join(blocks)


def extract_links(base_url: str, html: str) -> List[LinkCandidate]:
    soup = BeautifulSoup(html or "", "html.parser")
    links: List[LinkCandidate] = []
    seen = set()
    for anchor in soup.find_all("a", href=True):
        url = urljoin(base_url, anchor["href"])
        if url in seen or not url.startswith(("http://", "https://")):
            continue
        seen.add(url)
        links.append(LinkCandidate(url=url, text=" ".join(anchor.get_text(" ").split())))
    return links


async def crawl_url(url: str, timeout: float = 30.0) -> CrawledDocument:
    try:
        try:
            from crawl4ai import AsyncWebCrawler  # type: ignore

            async with AsyncWebCrawler() as crawler:
                result = await crawler.arun(url=url)
            html = getattr(result, "html", "") or ""
            markdown = getattr(result, "markdown", "") or html_to_markdownish(html)
            return CrawledDocument(
                url=url,
                title="",
                markdown=markdown,
                html=html,
                links=extract_links(url, html),
                status_code=200,
            )
        except Exception:
            async with httpx.AsyncClient(headers=REQUEST_HEADERS, follow_redirects=True, timeout=timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
            html = response.text
            soup = BeautifulSoup(html, "html.parser")
            title = " ".join((soup.title.get_text(" ") if soup.title else "").split())
            return CrawledDocument(
                url=str(response.url),
                title=title,
                markdown=html_to_markdownish(html),
                html=html,
                links=extract_links(str(response.url), html),
                status_code=response.status_code,
            )
    except Exception as exc:
        return CrawledDocument(url=url, error=str(exc))
