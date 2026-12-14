import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

BLOCK = {
    "html", "head", "body", "nav", "main", "header", "section", "article", "div", "p", "ul", "ol", "li",
    "table", "caption", "thead", "tbody", "tr", "th", "td", "h1", "h2", "h3", "h4", "h5", "h6",
    "figure", "figcaption", "title", "meta", "style",
}
VOID = {"meta", "img", "br", "hr", "link", "input"}
RAW = {"style", "script", "pre"}
EMPTY_ELEMENT = re.compile(r"<(p|ul|ol|div|span|section|table|caption)(\s[^>]*)?>\s*</\1>")


class Indenter(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.depth = 0
        self.raw = None
        self.closed_block = False

    def newline(self):
        self.out.append("\n" + "  " * self.depth)

    def handle_decl(self, decl):
        self.out.append(f"<!{decl}>")

    def handle_starttag(self, tag, attrs):
        text = self.get_starttag_text()
        if tag in BLOCK:
            self.newline()
        self.out.append(text)
        if tag in VOID:
            self.closed_block = tag in BLOCK
            return
        if tag in BLOCK:
            self.depth += 1
            self.closed_block = False
        if tag in RAW:
            self.raw = tag

    def handle_startendtag(self, tag, attrs):
        if tag in BLOCK:
            self.newline()
        self.out.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag in BLOCK:
            self.depth -= 1
            if self.closed_block:
                self.newline()
            self.closed_block = True
        self.out.append(f"</{tag}>")
        if tag == self.raw:
            self.raw = None

    def handle_data(self, data):
        if self.raw:
            self.out.append(data)
            return
        if not data.strip() and self.closed_block:
            return
        self.out.append(re.sub(r"\s+", " ", data))
        if data.strip():
            self.closed_block = False

    def handle_entityref(self, name):
        self.out.append(f"&{name};")
        self.closed_block = False

    def handle_charref(self, name):
        self.out.append(f"&#{name};")
        self.closed_block = False

    def handle_comment(self, data):
        pass


def clean(html):
    previous = None
    while previous != html:
        previous = html
        html = EMPTY_ELEMENT.sub("", html)
    indenter = Indenter()
    indenter.feed(html)
    indenter.close()
    lines = [line.rstrip() for line in "".join(indenter.out).split("\n")]
    return "\n".join(line for line in lines if line) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Clean up generated MRS HTML for review.")
    parser.add_argument("html", help="HTML file to clean in place")
    args = parser.parse_args(argv)
    path = Path(args.html)
    path.write_text(clean(path.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Cleaned {args.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
