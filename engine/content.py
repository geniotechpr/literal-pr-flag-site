"""Reads content/ into one plain model that any theme or output can use.

Nothing in here knows about the design. Themes get the model that load() returns.

The tables below list every setting a content file can have. They fill in what's left out,
they produce the error messages, and they decide what goes into content.json: a setting that
isn't in a table is never published there.
"""

import re
import unicodedata
from datetime import date
from dataclasses import dataclass, field as _field
from difflib import get_close_matches
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"

_md = MarkdownIt("commonmark", {"html": False, "typographer": False}).enable("table")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.S)
_SLUG = re.compile(r"[a-z0-9-]+")
_LINK = re.compile(r"\[[^\]]+\]\([^)\s]+\)|<https?://[^>\s]+>")
# A header's own link in Markdown: `## What changed {#result}`. Some editors write it as {\#result}.
_ANCHOR = re.compile(r"[ \t]*\{\\?#([^{}\s]*)\}[ \t]*$")
_NEEDED = object()


class ContentError(Exception):
    """A problem in a content file, worded for the person editing it."""


@dataclass
class Log:
    """What the build tells the editor. Never handed to a theme."""
    file: str = ""
    review: list = _field(default_factory=list)   # (file, note) from every `review:` list
    notices: list = _field(default_factory=list)  # not wrong, but worth a look


# What a content file can say -------------------------------------------------------------

@dataclass(frozen=True)
class Field:
    kind: str  # text, number, flag, words, pairs, items or group
    default: object = None
    table: dict = None
    private: bool = False
    links: bool = False  # whether the text can have links in it. A theme shows it with `| inline`.


TEXT, NEEDED = Field("text", ""), Field("text", _NEEDED)
RICH, NEEDED_RICH = Field("text", "", links=True), Field("text", _NEEDED, links=True)
WORDS = Field("words", links=True)
DRAFT = Field("flag", False, private=True)

LINK = {"label": NEEDED, "url": NEEDED, "text": TEXT, "show": Field("flag", True, private=True)}
AGENTS = {"content_signal": TEXT, "notes": WORDS}
SITE = {
    "name": NEEDED, "short_name": TEXT, "monogram": Field("text", "", private=True), "photo": TEXT,
    "photo_large": TEXT, "photo_alt": TEXT, "photo_caption": RICH,
    "role": NEEDED, "tagline": TEXT, "description": NEEDED_RICH, "url": NEEDED,
    "language": Field("text", "en"), "location": TEXT, "origin": TEXT, "languages": Field("pairs"),
    "email": TEXT, "links": Field("items", table=LINK), "sections": Field("words", _NEEDED, private=True),
    "footer": RICH, "agents": Field("group", table=AGENTS, private=True),
}

# An anchor is the end of a header's link, like #education. It stays the same when the words change.
ANCHOR = Field("text", "", private=True)
# The headings in a section that projects are listed under. A project picks one by its anchor.
GROUP = {"title": NEEDED, "anchor": NEEDED}
ROW = {"label": NEEDED, "text": RICH, "links": Field("flag", False)}
SECTION = {
    "nav": NEEDED, "headline": NEEDED, "lead": RICH, "summary": RICH, "rows": Field("items", table=ROW),
    "lessons": WORDS, "lessons_title": Field("text", "Lessons"), "timeline_title": Field("text", "Work history"),
    "education_title": Field("text", "Education"), "groups": Field("items", table=GROUP),
    **{f"{name}_anchor": Field("text", name, private=True) for name in ("lessons", "timeline", "education")},
}

# A project can point to one page on another site, like a published article.
OUTSIDE = {"label": TEXT, "url": TEXT}
METRIC = {"value": NEEDED, "label": NEEDED_RICH}
PROJECT = {
    "title": NEEDED, "summary": NEEDED_RICH, "group": TEXT, "kind": NEEDED, "year": TEXT, "role": RICH,
    "metrics": Field("items", table=METRIC), "tools": WORDS, "link": Field("group", table=OUTSIDE),
    "order": Field("number", 999, private=True), "draft": DRAFT,
}

ROLE = {"title": NEEDED, "dates": NEEDED}
HIGHLIGHT = {"label": NEEDED, "anchor": ANCHOR, "text": NEEDED_RICH}
JOB = {
    "company": NEEDED, "anchor": ANCHOR, "title": TEXT, "dates": NEEDED, "url": TEXT, "note": RICH, "text": RICH,
    "roles": Field("items", table=ROLE), "metrics": Field("items", table=METRIC),
    "highlights": Field("items", table=HIGHLIGHT), "education": Field("flag", False),
}


# Checking it -----------------------------------------------------------------------------

def _text(value, where, links=False):
    """One piece of text."""
    if isinstance(value, dict) and value:
        start, rest = next(iter(value.items()))
        raise ContentError(f"{where}: this text has a colon in it, so put the whole line in quotes: \"{start}: {rest}\"")
    if value is None or isinstance(value, (dict, list)):
        raise ContentError(f"{where}: this should be plain text.")
    if isinstance(value, bool):
        raise ContentError(f"{where}: put this word in quotes. Without them, yes, no, on and off mean true or false.")
    if not links and _LINK.search(str(value)):
        raise ContentError(f"{where}: links don't work here. Put the link in a sentence instead, such as a `summary` or a `text`, "
                           "or in the text below the settings.")
    return str(value).strip()


def _label(item):
    names = ("title", "label", "name", "client", "company", "value", "dates")
    name = next((item[n] for n in names if item.get(n)), "") if isinstance(item, dict) else ""
    return f" ({name})" if name else ""


def _value(value, field, where, key, log):
    at = f"{where}, {key}"
    if value in (None, "", []):
        if field.default is _NEEDED:
            raise ContentError(f"{where}: '{key}' is missing or empty.")
        if field.kind in ("words", "items"):
            return []
        if field.kind not in ("pairs", "group"):
            return field.default
        value = {}
    if field.kind == "text":
        return _text(value, at, field.links)
    if field.kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ContentError(f"{where}: '{key}' must be a number without quotes, like {key}: 3")
        return value
    if field.kind == "flag":
        if not isinstance(value, bool):
            raise ContentError(f"{where}: '{key}' must be true or false.")
        return value
    if field.kind == "pairs":
        if not isinstance(value, dict):
            raise ContentError(f"{where}: '{key}' needs a code and a name for each, like {{en: English, es: Español}}")
        return {_text(k, at): _text(v, at) for k, v in value.items()}
    if field.kind == "group":
        return _clean(value, field.table, at, log)
    if not isinstance(value, list):
        raise ContentError(f"{where}: '{key}' must be a list. Put each item on its own line, starting with a dash.")
    if field.kind == "words":
        return [_text(item, f"{at} {i}", field.links) for i, item in enumerate(value, 1)]
    needed = {name for name, f in field.table.items() if f.default is _NEEDED}
    for i, (item, after) in enumerate(zip(value, value[1:]), 1):
        # One item written as two, because its second line has a dash too.
        if isinstance(item, dict) and isinstance(after, dict) and needed & after.keys() - item.keys() and needed & item.keys() - after.keys():
            name = next(iter(after))
            raise ContentError(f"{at} {i}{_label(item)}: the `{name}` line after it starts with its own dash, so it counts as a separate item. "
                               f"Take out that dash, and line up `{name}` with `{next(iter(item))}`.")
    return [_clean(item, field.table, f"{at} {i}{_label(item)}", log) for i, item in enumerate(value, 1)]


def _clean(data, table, where, log):
    """The same settings, checked, with every known one present. Takes out the review notes."""
    if not isinstance(data, dict):
        raise ContentError(f"{where}: this should be settings like 'title: Something'.")
    data = dict(data)
    notes = data.pop("review", None) or []
    for i, note in enumerate([notes] if isinstance(notes, str) else _value(notes, WORDS, where, "review", log), 1):
        log.review.append((log.file, _text(note, f"{where}, review {i}", True)))
    for key, value in data.items():
        if key in table:
            continue
        if value is None:
            raise ContentError(
                f"{where}: I don't know the setting '{key}', and it has no value. "
                "If it's part of a sentence with a comma or a colon in it, put the whole sentence in quotes.")
        close = get_close_matches(str(key), table, 1)
        hint = f"Did you mean '{close[0]}'?" if close else "The site's own theme and content.json leave it out."
        log.notices.append(f"{where}: I don't know the setting '{key}'. {hint}")
    return data | {key: _value(data.get(key), field, where, key, log) for key, field in table.items()}


def public(data, table):
    """Only the settings in a table, without the private and empty ones. For content.json."""
    out = {}
    for key, field in table.items():
        value = data[key]
        if field.private or value in (None, "", [], {}, False):
            continue
        if field.kind == "items":
            value = [public(item, field.table) for item in value]
        elif field.kind == "group":
            value = public(value, field.table)
        if value:
            out[key] = value
    return out


# Reading the files -----------------------------------------------------------------------

def _slug(words):
    words = unicodedata.normalize("NFKD", re.sub("['’]", "", words)).encode("ascii", "ignore").decode()
    return re.sub("[^a-z0-9]+", "-", words.lower()).strip("-")


def _add_anchors(state):
    """Gives every Markdown header an id, so an address can end in it."""
    for header, words in zip(state.tokens, state.tokens[1:]):
        if header.type == "heading_open":
            own = _ANCHOR.search(words.content)
            words.content = _ANCHOR.sub("", words.content)
            header.attrSet("id", own[1] if own else _slug(words.content))
            header.meta["own"] = bool(own)


_md.core.ruler.after("block", "anchors", _add_anchors)


def html(text):
    return _md.render(text or "")


def without_anchors(text):
    """The Markdown as people and agents read it, without the {#...} after each header."""
    return "\n".join(_ANCHOR.sub("", line) if line.startswith("#") else line for line in text.split("\n"))


def inline(text):
    return _md.renderInline(str(text or ""))


def plain(text):
    """Only the words, for places that can't have links, like search results."""
    words = _md.parseInline(str(text or ""))[0].children or []
    return "".join(" " if t.type in ("softbreak", "hardbreak") else t.content for t in words)


def name_of(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _read(path, why=""):
    if not path.exists():
        raise ContentError(f"{name_of(path)} is missing.{why}")
    return path.read_text(encoding="utf-8")


def read_yaml(text, path):
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as err:
        mark = getattr(err, "problem_mark", None)
        where = f" near line {mark.line + 1}" if mark else ""
        raise ContentError(
            f"{name_of(path)}{where}: {getattr(err, 'problem', err)}. "
            "If the text has a colon or a # in it, put the whole value in quotes."
        ) from None


def _settings_file(path, table, log):
    log.file = name_of(path)
    return _clean(read_yaml(_read(path), path) or {}, table, log.file, log)


def _list_file(path, table, item, log):
    log.file = name_of(path)
    return _value(read_yaml(_read(path), path), Field("items", table=table), log.file, item, log)


def _markdown_file(path, table, log, why=""):
    log.file = name_of(path)
    match = _FRONT.match(_read(path, why))
    if not match:
        raise ContentError(f"{log.file}: the file must start with settings between two --- lines.")
    # Keep the lines above the settings, so error messages count from the top of the file.
    data = read_yaml("\n" * match.string[:match.start(1)].count("\n") + match[1], path) or {}
    data = _clean(data, table, log.file, log)
    return data | {"body": _COMMENT.sub("", match[2]).strip()}


def _load_site(url, log):
    site = _settings_file(CONTENT / "site.yaml", SITE, log)
    site["url"] = (url or site["url"]).rstrip("/")
    site["short_name"] = site["short_name"] or site["name"]
    site["links"] = [link for link in site["links"] if link["show"]]
    if site["email"]:
        site["links"].append({"label": "Email", "url": f"mailto:{site['email']}", "text": site["email"], "show": True})

    site["footer"] = site["footer"].replace("{year}", str(date.today().year))

    # Compare with the real file names: some computers ignore upper and lower case, the web doesn't.
    folder = CONTENT / "images"
    names = [p.name for p in folder.iterdir()] if folder.exists() else []
    for key in ("photo", "photo_large"):
        photo = site[key]
        if not photo or photo in names:
            continue
        close = next((n for n in names if n.lower() == photo.lower()), None)
        hint = f" Did you mean {close}?" if close else f" Put the picture there, or set {key} to \"\"."
        raise ContentError(f"content/site.yaml: {key} is '{photo}', but content/images/ has no file with that exact name.{hint}")
    return site


def _load_sections(site, log):
    """The sections on the site, and the project headings in the sections that aren't."""
    sections, off = [], set()
    for i, key in enumerate(site["sections"]):
        if not _SLUG.fullmatch(key) or key in site["sections"][:i]:
            raise ContentError(f"content/site.yaml, sections: '{key}' must be listed once, in lowercase letters, numbers and dashes.")
        section = _markdown_file(CONTENT / "sections" / f"{key}.md", SECTION, log, " It's listed in `sections` in content/site.yaml.")
        for n, row in enumerate(section["rows"], 1):
            if not (row["text"] or row["links"]):
                raise ContentError(f"{log.file}, rows {n} ({row['label']}): this row needs 'text', or 'links: true'.")
        section.update(key=key, number=f"{i + 1:02}", url="/" if i == 0 else f"/{key}/")
        sections.append(section)
    for path in sorted((CONTENT / "sections").glob("*.md")):
        if path.stem not in site["sections"]:
            log.notices.append(f"{name_of(path)} isn't on the site. Add {path.stem} to `sections` in content/site.yaml to show it.")
            try:
                off |= {group["anchor"] for group in _markdown_file(path, SECTION, Log())["groups"]}
            except ContentError:
                pass  # An unfinished section that isn't on the site shouldn't stop the build.
    if "career" not in site["sections"]:
        log.notices.append("There is no `career` section, so your work history isn't on the site.")
    return sections, off


def _load_projects(log):
    projects = []
    for path in sorted((CONTENT / "projects").glob("*.md")):
        if not _SLUG.fullmatch(path.stem):
            raise ContentError(f"{name_of(path)}: use only lowercase letters, numbers and dashes in the file name.")
        project = _markdown_file(path, PROJECT, log)
        link = project["link"]
        if any(link.values()) and not (link["label"] and link["url"].startswith("https://")):
            raise ContentError(f"{log.file}, link: it needs a 'label' and a 'url' that starts with https://")
        project["link"] = link if link["url"] else None
        projects.append(project | {"slug": path.stem})
    return sorted(projects, key=lambda p: (p["order"], p["title"]))


def _grouped(projects, sections, off, log):
    """Puts each project under the heading it picks, in the section that has it. Returns the ones on the site."""
    places = {}
    for section in sections:
        for group in section["groups"]:
            if group["anchor"] in places:
                raise ContentError(f"content/sections/{section['key']}.md, groups: two headings have the anchor '{group['anchor']}'. Give one of them another.")
            places[group["anchor"]] = section, group
            group["projects"] = []
    for project in projects:
        name = project["group"]
        if name in places:
            section, group = places[name]
            project.update(section=section["key"], url=f"/{section['key']}/{project['slug']}/")
            group["projects"].append(project)
        elif name not in off:
            raise ContentError(f"content/projects/{project['slug']}.md: 'group' must be one of these: {', '.join(places)}. "
                               "Each one is the `anchor` of a heading, under `groups` in a content/sections/ file.")
    for section in sections:
        for group in section["groups"]:
            if not group["projects"]:
                log.notices.append(f"content/sections/{section['key']}.md: the heading “{group['title']}” isn't shown, because no project has `group: {group['anchor']}`.")
        section["groups"] = [group for group in section["groups"] if group["projects"]]
    return [project for section in sections for group in section["groups"] for project in group["projects"]]


def _load_timeline(log):
    timeline = _list_file(CONTENT / "career/timeline.yaml", JOB, "job", log)
    for i, job in enumerate(timeline, 1):
        if not (job["title"] or job["roles"]):
            raise ContentError(f"content/career/timeline.yaml, job {i} ({job['company']}): this job needs a 'title', or a list of 'roles'.")
    return timeline


def _headers(model):
    """Every header with a link: page, file, words, anchor, whether it's fixed, and how to set it.

    An anchor that's left out comes from the words, and is filled in here.
    """
    def written(page, file, text):
        tokens = _md.parse(text)
        for header, words in zip(tokens, tokens[1:]):
            if header.type == "heading_open":
                anchor = header.attrGet("id")
                yield page, file, words.content, anchor, header.meta["own"], f"write `{{#{anchor}}}` at the end of that line"

    def setting(file, item, words, fixed=False):
        fixed = fixed or bool(item["anchor"])
        item["anchor"] = item["anchor"] or _slug(words)
        return "", file, words, item["anchor"], fixed, f"add `anchor: {item['anchor']}` under it"

    # A design can show all the sections on one page, so they share one set of links.
    for section in model["sections"]:
        file = f"content/sections/{section['key']}.md"
        yield from written("", file, section["body"])
        for group in section["groups"]:
            yield "", file, group["title"], group["anchor"], True, "change its `anchor`"
        if section["key"] == "career":
            for name in ("lessons", "timeline", "education"):
                yield "", file, section[f"{name}_title"], section[f"{name}_anchor"], True, f"change `{name}_anchor`"
    for job in model["timeline"]:
        yield setting("content/career/timeline.yaml", job, job["company"], fixed=True)
        for highlight in job["highlights"]:
            yield setting("content/career/timeline.yaml", highlight, highlight["label"])
    for project in model["projects"]:
        yield from written(project["slug"], f"content/projects/{project['slug']}.md", project["body"])


def _check_anchors(model, log):
    """Two headers can't share a link, and a link shouldn't change just because the words do."""
    sections, used = {s["key"] for s in model["sections"]}, {}
    for page, file, words, anchor, fixed, how in _headers(model):
        if not _SLUG.fullmatch(anchor):
            raise ContentError(f"{file}: the header “{words}” needs a link of lowercase letters, numbers and dashes, like #first-projects.")
        if anchor in sections or anchor.endswith("-panel"):
            raise ContentError(f"{file}: the header “{words}” can't use the link #{anchor}, because the design uses that name. Pick another.")
        if (page, anchor) in used:
            raise ContentError(f"{file}: the headers “{used[page, anchor]}” and “{words}” have the same link, #{anchor}. Give one of them another.")
        used[page, anchor] = words
        if not fixed:
            log.notices.append(f"{file}: rewording the header “{words}” would break its link, #{anchor}. To keep the link, {how}.")


def load(url=None):
    """The whole site as one dict, and the Log. Pass url to preview under a local address."""
    log = Log()
    site = _load_site(url, log)
    projects = _load_projects(log)
    # Taking a section out of site.yaml takes its content off the whole site, agent files included.
    sections, off = _load_sections(site, log)
    published = _grouped([p for p in projects if not p["draft"]], sections, off, log)
    model = {"site": site, "sections": sections, "timeline": [], "projects": published}
    if "career" in site["sections"]:
        model["timeline"] = _load_timeline(log)
    _check_anchors(model, log)
    return model, log
