"""Selectors over pinned local demographic source documents."""

import csv
import io
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from pypdf import PdfReader

from municipal_framework.sk.population_input import local_bytes, pinned


class Tables(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.tables = []
        self.text = []
        self.table_depth = 0
        self.row = None
        self.cell = None
        self.feed(raw)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table_depth += 1
            if self.table_depth == 1:
                self.tables.append([])
        elif self.table_depth == 1 and tag == "tr":
            self.row = []
        elif self.row is not None and tag in {"td", "th"}:
            self.cell = []

    def handle_data(self, data):
        self.text.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "table" and self.table_depth:
            self.table_depth -= 1
        elif self.table_depth == 1 and tag in {"th", "td"} and self.cell is not None:
            self.row.append(clean(" ".join(self.cell)))
            self.cell = None
        elif self.table_depth == 1 and tag == "tr" and self.row is not None:
            self.tables[-1].append(self.row)
            self.row = None


def clean(text):
    return " ".join(text.split())


class Original:
    """Lazy page/cell access. Selectors use positive one-based indices."""

    def __init__(self, spec, raw):
        self.spec = spec
        self.format = spec["format"]
        self.pages = {}
        if self.format == "pdf":
            self.data = PdfReader(io.BytesIO(raw))
            if self.data.is_encrypted:
                raise ValueError("Encrypted source PDF")
        else:
            body = raw.decode(spec["encoding"])
            if self.format == "html":
                self.data = Tables(body)
            else:
                if spec.get("partial_range"):
                    body = body.rsplit("\n", 1)[0]
                self.data = list(
                    csv.reader(io.StringIO(body), delimiter=spec["delimiter"], strict=True)
                )

    def cell(self, selector):
        mode = selector["mode"]
        if mode == "text":
            body = (
                clean(" ".join(self.data.text))
                if self.format == "html"
                else " ".join(self.pdf_lines(selector["page"]))
            )
            quote = clean(selector["quote"])
            if not quote or body.count(quote) != 1:
                raise ValueError("Pinned evidence quote missing or ambiguous")
            token = selector.get("token", quote)
            if quote.count(token) != 1:
                raise ValueError("Pinned evidence token missing or ambiguous in its quote")
            return token
        if mode == "pdf_line" and self.format == "pdf":
            line = clean(selector["line"])
            if self.pdf_lines(selector["page"]).count(line) != 1:
                raise ValueError(f"Pinned PDF line missing or ambiguous on page {selector['page']}")
            if "field" in selector:
                return line.split()[selector["field"] - 1]
            token = selector.get("token", line)
            if len(re.findall(r"(?<!\d)" + re.escape(token) + r"(?!\d)", line)) != 1:
                raise ValueError("Pinned PDF token missing or ambiguous in its line")
            return token
        if self.format == "html" and mode == "html_cell":
            rows = self.data.tables[selector["table"] - 1]
        elif self.format == "csv" and mode == "csv_cell":
            rows = self.data
        else:
            raise ValueError("Selector and source format disagree")
        row = rows[selector["row"] - 1]
        column = selector["column"] - 1
        if clean(row[selector.get("label_column", 1) - 1]) != clean(selector["label"]):
            raise ValueError("Source row label or identity selector changed")
        if "header" in selector and clean(rows[0][column]) != clean(selector["header"]):
            raise ValueError("Source column header changed")
        token = clean(row[column])
        if "prefix" in selector:
            if not token.startswith(selector["prefix"] + " "):
                raise ValueError("Source cell prefix changed")
            token = token.removeprefix(selector["prefix"] + " ")
        return token

    def pdf_lines(self, page):
        if self.format != "pdf":
            raise ValueError("PDF page selector requires PDF input")
        if page not in self.pages:
            self.pages[page] = [
                clean(line)
                for line in self.data.pages[page - 1]
                .extract_text(extraction_mode="layout")
                .splitlines()
            ]
        return self.pages[page]


def originals(manifest, directory):
    documents = {}
    for name, spec in manifest["documents"].items():
        target = urlsplit(spec["url"])
        if (
            target.scheme != "https"
            or not target.netloc
            or target.username
            or target.port
            or target.fragment
            or target.netloc != spec["official_host"]
        ):
            raise ValueError("Invalid official document URL or host")
        raw = pinned(local_bytes(directory / spec["sha256"]), spec["sha256"], name)
        expected = {"html": "text/html", "pdf": "application/pdf", "csv": "text/csv"}
        allowed = {expected[spec["format"]]}
        if spec["format"] == "csv":
            allowed.add("application/octet-stream")
        if spec["mime"] not in allowed:
            raise ValueError("Unexpected pinned document MIME type")
        document = Original(spec, raw)
        for marker in spec["scope_evidence"]:
            if document.cell(marker["selector"]) != marker["expected"]:
                raise ValueError(f"Document scope evidence changed: {name}")
        documents[name] = document
    return documents
