"""Read-only checks on explicit HTML tags. No script execution or resource loading."""

from dataclasses import dataclass
from html.parser import HTMLParser


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
RAW_TEXT = {"textarea", "title", "script", "style"}


@dataclass
class Element:
    tag: str
    line: int
    bare: bool
    children: int = 0
    has_text: bool = False
    only_child_chain: int = 0


class Markup(HTMLParser):
    """Measure the source, without pretending to build the browser's live DOM."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.elements = 0
        self.depth = 0
        self.balanced = True
        self.styles = {}
        self.payloads = {}
        self.handlers = []
        self.ids = {}
        self.duplicate_ids = []
        self.wrappers = []
        self.template_depth = 0

    def handle_starttag(self, tag, attrs):
        line, _ = self.getpos()
        self.elements += 1
        self.depth = max(self.depth, len(self.stack) + 1)
        if self.stack:
            self.stack[-1].children += 1

        for name, value in attrs:
            if not value:
                continue
            if name == "style":
                self.styles.setdefault(value.strip(), []).append(line)
            elif name.startswith("data-") or value.startswith("data:"):
                if len(value.encode("utf-8")) >= 64:
                    self.payloads.setdefault((name, value), []).append(line)
            elif name.startswith("on") and len(name) > 2:
                self.handlers.append(line)
            elif name == "id" and not self.template_depth:
                if value in self.ids:
                    self.duplicate_ids.append((self.ids[value], line))
                else:
                    self.ids[value] = line

        if tag == "template":
            self.template_depth += 1
        if tag not in VOID:
            self.stack.append(Element(tag, line, tag == "div" and not attrs))
        if tag in RAW_TEXT:
            self.set_cdata_mode(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)
            self.clear_cdata_mode()

    def handle_data(self, data):
        if self.stack and data.strip():
            self.stack[-1].has_text = True

    def handle_endtag(self, tag):
        if not self.stack or tag != self.stack[-1].tag:
            # Optional closing tags make the source stack diverge from the DOM.
            self.balanced = False
            return
        current = self.stack.pop()
        if tag == "template":
            self.template_depth -= 1
        if current.bare and current.children == 1 and not current.has_text:
            chain = 1 + current.only_child_chain
            if self.stack:
                self.stack[-1].only_child_chain = chain
            if chain == 3:
                self.wrappers.append(current.line)

    def result(self):
        paired = self.balanced and not self.stack
        return {
            "elements": self.elements,
            "source_depth": self.depth if paired else None,
            "wrappers": self.wrappers if paired else [],
            "duplicate_ids": self.duplicate_ids if paired else [],
            "inline_events": self.handlers,
            "repeated_styles": [
                lines for lines in self.styles.values() if len(lines) >= 3
            ],
            "repeated_payloads": [
                {"name": name, "value_bytes": len(value.encode("utf-8")), "lines": lines}
                for (name, value), lines in self.payloads.items() if len(lines) >= 3
            ],
        }


def inspect_markup(text):
    parser = Markup()
    parser.feed(text)
    parser.close()
    return parser.result()
