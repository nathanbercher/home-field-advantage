"""Read the team table from a saved Wikipedia league page (standard library only).

Cells that span several rows or columns are repeated into each one. Each cell is
(text, [linked article titles]); footnote markers are left out of the text.
"""
import re
from html.parser import HTMLParser
from urllib.parse import unquote


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script", "sup"):
            self.skip += 1
        if tag == "table":
            self.stack.append({"rows": [], "cell": None})
            return
        if not self.stack:
            return
        t = self.stack[-1]
        if tag == "tr":
            t["rows"].append([])
            t["cell"] = None
        elif tag in ("td", "th") and t["rows"]:
            t["cell"] = {"text": [], "links": [], "rs": int(a.get("rowspan") or 1),
                         "cs": int(a.get("colspan") or 1)}
            t["rows"][-1].append(t["cell"])
        elif tag == "a" and t["cell"] is not None and not self.skip:
            href = a.get("href") or ""
            m = re.match(r"^(?:https://en\.wikipedia\.org)?(?:/wiki/|\./)([^#?]+)", href)
            if m and ":" not in m.group(1).split("_")[0]:
                t["cell"]["links"].append(unquote(m.group(1)).replace("_", " "))

    def handle_endtag(self, tag):
        if tag in ("style", "script", "sup"):
            self.skip -= 1
        if tag == "table" and self.stack:
            self.tables.append(self.stack.pop()["rows"])

    def handle_data(self, data):
        if self.stack and not self.skip and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"]["text"].append(data)


def _grid(rows):
    out, carry = [], {}
    for row in rows:
        line, col, cells = [], 0, list(row)
        while cells or col in carry:
            if col in carry:
                left, value = carry[col]
                line.append(value)
                if left == 1:
                    del carry[col]
                else:
                    carry[col] = (left - 1, value)
                col += 1
                continue
            c = cells.pop(0)
            value = (" ".join("".join(c["text"]).split()), c["links"])
            for _ in range(c["cs"]):
                line.append(value)
                if c["rs"] > 1:
                    carry[col] = (c["rs"] - 1, value)
                col += 1
        out.append(line)
    return out


def team_table(path, team_col, venue_col):
    """Return (header names, data rows) of the first table with both columns."""
    p = _Tables()
    with open(path, encoding="utf-8") as f:
        p.feed(f.read())
    for rows in p.tables:
        g = _grid(rows)
        if not g:
            continue
        head = [re.sub(r"\[.*?\]", "", text) for text, _ in g[0]]
        if team_col in head and venue_col in head and len(g) >= 28:
            return head, [r for r in g[1:] if len(r) > head.index(venue_col)]
    raise ValueError(f"no team table in {path}")
