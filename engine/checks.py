"""Stops a build that would publish something private or broken. Rules are in publish-rules.yaml."""

import re
from difflib import get_close_matches
from html import unescape
from urllib.parse import unquote

import yaml

from .content import CONTENT, ROOT, ContentError, name_of

TEXT = (".html", ".md", ".txt", ".json", ".xml", ".js", ".css")
PICTURES = (".jpg", ".jpeg", ".png", ".webp", ".avif")
# The GPS entry in a photo's Exif data, in both byte orders, and its XMP version.
LOCATION = (b"\x25\x88\x04\x00\x01\x00\x00\x00", b"\x88\x25\x00\x04\x00\x00\x00\x01", b"GPSLatitude")

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}", re.I)
_HTML_LINK = re.compile(r'(?:href|src|content)="([^"]+)"')
# A link that starts like a page name, such as www.example.com without its https://.
_HALF_LINK = re.compile(r'<a [^>]*?href="(?![a-z][a-z0-9+.-]*:|[/#])([^"]*)"', re.I)
_MD_LINK = re.compile(r"\]\(<?([^)\s>]+)")
_ID = re.compile(r'\sid="([^"]+)"')
_INLINE = re.compile(r'<style\b[^>]*>|<[^>]*\sstyle="[^"]*"', re.I)


def _norm(text):
    """Line breaks, curly quotes and HTML codes shouldn't hide a match."""
    text = unescape(text).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("\u2011", "-")
    return re.sub(r"\s+", " ", text)


def _source(phrase):
    """Where a phrase is written, so the message names the file to edit."""
    phrase = _norm(phrase).lower()
    for folder, kinds in ((CONTENT, (".md", ".yaml")), (ROOT / "themes", (".html", ".yaml"))):
        spots = []
        for path in sorted(p for p in folder.rglob("*") if p.suffix in kinds):
            text = path.read_text(encoding="utf-8")
            line = next((i for i, x in enumerate(text.splitlines(), 1) if phrase in _norm(x).lower()), None)
            if line or phrase in _norm(text).lower():
                spots.append(f"{name_of(path)}, line {line}" if line else name_of(path))
        if spots:
            return " and ".join(spots[:3])
    return None


def _rules():
    data = yaml.safe_load((ROOT / "publish-rules.yaml").read_text(encoding="utf-8")) or {}
    return [(re.compile(rule["pattern"], re.I), rule["why"]) for rule in data.get("block", [])]


def drafts():
    """The file names of stories marked `draft: true`."""
    names = []
    for path in (CONTENT / "projects").glob("*.md"):
        front = path.read_text(encoding="utf-8").split("---", 2)
        if len(front) == 3 and (yaml.safe_load(front[1]) or {}).get("draft"):
            names.append(path.stem)
    return sorted(names)


def draft_leaks(files):
    return [f"{path} has the draft '{name}' in it." for name in drafts() for path, body in sorted(files.items())
            if f"/{name}/" in f"/{path}" or f"/{name}/".encode() in body]


def private_text(files, model, log):
    """A readable line for each phrase in the built files that shouldn't be public."""
    found = {}
    rules = _rules()
    email = model["site"]["email"].lower()
    # Very short notes ("new photo?") would match ordinary text.
    notes = [_norm(note) for _, note in log.review if len(note.split()) > 3]

    for path, data in sorted(files.items()):
        if not path.endswith(TEXT):
            continue
        text = _norm(data.decode("utf-8"))
        for match in _EMAIL.finditer(text):
            if match[0].lower() != email:
                found.setdefault((match[0], "It is an email address that isn't the one in site.yaml"), path)
        for pattern, why in rules:
            for match in pattern.finditer(text):
                found.setdefault((match[0], why), path)
        for note in notes:
            if note in text:
                found.setdefault((note, "It is a private review note"), path)
    return [f"“{phrase}” in {_source(phrase) or path}. {why}." for (phrase, why), path in found.items()]


def _written(link):
    """Where the content has exactly this address: in a Markdown link, or as a setting."""
    address = re.compile(rf'(?:\]\(<?|: *["\']?){re.escape(unquote(link))}["\'>)\s]')
    return " and ".join(f"{name_of(path)}, line {number}" for path in sorted(CONTENT.rglob("*")) if path.suffix in (".md", ".yaml")
                        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(True), 1) if address.search(line))


def site_links(files, base):
    """(built file, address, header) for every link to this same site."""
    for path, data in files.items():
        pattern = _HTML_LINK if path.endswith(".html") else _MD_LINK if path.endswith((".md", ".txt")) else None
        for link in pattern.findall(data.decode("utf-8")) if pattern else ():
            link = unescape(link)
            if link.startswith(base + "/"):
                link = link[len(base):]
            if link.startswith("/") and not link.startswith("//"):
                address, _, header = link.partition("#")
                yield path, unquote(address.split("?")[0]), unquote(header)


def dead_links(files, base):
    """A readable line for each link to a page, header or picture that isn't on the site."""
    dead, half = {}, {}
    for path, link, header in site_links(files, base):
        name = link.lstrip("/")
        page = f"{name.rstrip('/')}/index.html".lstrip("/")
        if name not in files and page not in files:
            # Links in the Markdown versions end in index.md. People write the page's address.
            dead.setdefault((link.removesuffix("index.md"), "which isn't on the site. Take the link out, or bring that page back."), path)
        elif header:
            headers = _ID.findall(files[name if name in files else page].decode("utf-8", "ignore"))
            if header not in headers:
                close = get_close_matches(header, headers, 1)
                hint = f"Did you mean #{close[0]}?" if close else "Take the # and what follows out, or bring that header back."
                dead.setdefault((f"{link}#{header}", f"but no header there has that link. {hint}"), path)
    for path, data in files.items():
        for link in _HALF_LINK.findall(data.decode("utf-8")) if path.endswith(".html") else ():
            half.setdefault(unescape(link), path)
    return [f"{_written(link) or path} links to {link or 'nothing'}, so the link won't work. "
            "Start it with https:// for another site, or / for a page here." for link, path in half.items()] + [
        f"{_source(link) or path} links to {link}, {why}" for (link, why), path in dead.items()]


def blocked_styles(files, rules):
    """A line for each page with styles written in it, which browsers ignore under the site's Content-Security-Policy."""
    if "'unsafe-inline'" in rules["/*"]["Content-Security-Policy"]:
        return []
    return [f"{path} has {found[0].strip()}. Move it to a .css file in the theme." for path, data in sorted(files.items())
            if path.endswith(".html") and (found := _INLINE.search(data.decode("utf-8")))]


def picture(path):
    """A picture's bytes, once it's safe to publish."""
    if path.suffix.lower() not in PICTURES:
        raise ContentError(f"{name_of(path)}: browsers can't all show this kind of file. Export it as a JPEG or PNG.")
    data = path.read_bytes()
    if any(mark in data for mark in LOCATION):
        raise ContentError(f"{name_of(path)} has the place it was taken saved inside it. Export it again without location.")
    return data
