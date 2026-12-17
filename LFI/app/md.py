"""Mini-rendu Markdown → HTML (0 dépendance) pour l'article LFI.

Couvre ce que les experts produisent : titres ##/###, listes -, gras **,
italique *, paragraphes. Les citations [entre crochets] sont conservées telles
quelles (elles pointent vers les sources leechées).
"""
from __future__ import annotations

import html
import re


def _inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text


def render(md: str) -> str:
    out: list[str] = []
    in_list = False
    for block in re.split(r"\n{2,}", (md or "").strip()):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        if all(re.match(r"^\s*[-*•]\s+", ln) for ln in lines):
            if in_list:
                out.append("</ul>")
            items = "".join(
                "<li>" + _inline(re.sub(r"^\s*[-*•]\s+", "", ln)) + "</li>"
                for ln in lines)
            out.append("<ul>" + items)
            in_list = True
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        first = lines[0]
        m = re.match(r"^(#{1,4})\s+(.*)$", first)
        if m:
            level = min(len(m.group(1)) + 1, 5)
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            lines = lines[1:]
        if lines:
            out.append("<p>" + "<br>".join(_inline(ln) for ln in lines) + "</p>")
    if in_list:
        out.append("</ul>")
    return "\n".join(out)
