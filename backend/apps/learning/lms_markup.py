"""Sanitise LMS HTML and route embedded pictures through local entitlement checks."""

from html import escape
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

from core import html


class SourceImages(HTMLParser):
    def __init__(self, assets, image_url):
        super().__init__(convert_charrefs=False)
        self.assets = {a["uri"]: a for a in assets if a.get("kind") == "image"}
        self.image_url = image_url
        self.output = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            src = next((v for k, v in attrs if k == "src"), "") or ""
            try:
                p = urlsplit(src)
                uri = urlunsplit((p.scheme, p.netloc, p.path, "", ""))
            except ValueError:
                uri = ""
            asset = self.assets.get(uri)
            attrs = [(k, v) for k, v in attrs if k != "src"]
            if asset and self.image_url:
                attrs.append(("src", self.image_url(asset["id"])))
            else:
                attrs = [(k, v) for k, v in attrs if k != "alt"] + [("alt", "Image unavailable")]
        self.output.append(
            "<" + tag + "".join(" " + k + '="' + escape(v or "", quote=True) + '"' for k, v in attrs) + ">"
        )

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self.output.append("</" + tag + ">")

    def handle_data(self, data):
        self.output.append(data)

    def handle_entityref(self, name):
        self.output.append("&" + name + ";")

    def handle_charref(self, name):
        self.output.append("&#" + name + ";")


def source_html(value, assets=(), image_url=None):
    cleaned = html.clean(value, limit=8 * 1024 * 1024)
    if "<img" not in cleaned.casefold():
        return cleaned
    parser = SourceImages(assets, image_url)
    parser.feed(cleaned)
    parser.close()
    return "".join(parser.output)
