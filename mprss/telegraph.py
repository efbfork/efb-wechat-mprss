"""
Reads back the reading pages that efb-mp-instantview-middleware publishes on telegra.ph,
so that an article is fetched from WeChat only once.
"""

import json
import re
from functools import lru_cache
from html import escape
from typing import List, Optional, TypedDict, Union
from urllib.parse import quote, urlsplit
from urllib.request import urlopen


class Element(TypedDict, total=False):
    """A Telegraph node that is not plain text."""

    tag: str
    attrs: dict[str, str]
    children: List["Node"]


Node = Union[str, Element]

# A paragraph that holds one of these is a wrapper (WeChat's sections): only its content is written.
_BLOCKS = {"p", "figure", "blockquote", "aside", "ul", "ol", "pre", "h3", "h4", "hr"}


@lru_cache(maxsize=None)  # A published page is never edited.
def _page(path: str) -> Optional[List[Node]]:
    """The content of one page; None if there is no such page. OSError or ValueError: ask again later."""
    url = f"https://api.telegra.ph/getPage/{quote(path, safe='%')}?return_content=true"
    with urlopen(url, timeout=20) as response:
        answer = json.load(response)
    if answer["ok"]:
        return answer["result"]["content"]
    if answer["error"] == "PAGE_NOT_FOUND":
        return None
    raise OSError(f"telegra.ph refused ({answer['error']})")


# What XML, which the feed is written in, has no place for.
_NOT_IN_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _next_page(node: Node) -> Optional[str]:
    """The address in the middleware's link to the following page of a long article."""
    if isinstance(node, str) or node.get("tag") != "p":
        return None
    children = node.get("children", [])
    if len(children) != 1 or isinstance(children[0], str) or children[0].get("children") != ["下一页"]:
        return None
    url = children[0].get("attrs", {}).get("href", "")
    return url if url.startswith("https://telegra.ph/") else None


def _html(node: Node) -> str:
    if isinstance(node, str):
        return escape(node)
    tag = node.get("tag", "p")
    children = node.get("children", [])
    inner = "".join(map(_html, children))
    if tag == "p" and any(not isinstance(c, str) and c.get("tag") in _BLOCKS for c in children):
        return inner
    attrs = "".join(f' {name}="{escape(value)}"' for name, value in node.get("attrs", {}).items()
                    if name in ("href", "src"))
    if tag in ("br", "hr", "img"):
        return f"<{tag}{attrs}/>"
    return f"<{tag}{attrs}>{inner}</{tag}>"


def article_html(url: str) -> Optional[str]:
    """
    The whole article that starts on the page at `url`, as HTML.

    None if telegra.ph has no such page; OSError or ValueError if it could not be asked.
    """
    nodes: List[Node] = []
    following: Optional[str] = url
    while following:
        page = _page(urlsplit(following).path.lstrip("/"))
        if page is None:
            return None
        following = _next_page(page[-1]) if page else None
        nodes += page[:-1] if following else page
    return _NOT_IN_XML.sub("", "".join(map(_html, nodes)))
