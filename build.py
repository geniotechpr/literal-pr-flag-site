#!/usr/bin/env python3
"""Build the site into dist/.

    python build.py                    the real site
    python build.py --theme starter    the same content in another design
"""

import argparse
import hashlib
import shutil
import sys

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

from engine import checks, content, outputs
from engine.content import ROOT, ContentError

# The design visitors get. To launch a new one, put its folder name here.
LIVE_THEME = "flag"


def _theme(name):
    folder = ROOT / "themes" / name
    if not (folder / "page.html").exists():
        raise ContentError(f"There is no theme called '{name}'. It needs a themes/{name}/page.html file.")
    config = folder / "theme.yaml"
    settings = (yaml.safe_load(config.read_text(encoding="utf-8")) or {}) if config.exists() else {}
    assets = {f"assets/{p.relative_to(folder / 'assets').as_posix()}": p.read_bytes()
              for p in sorted((folder / "assets").rglob("*")) if p.is_file() and not _junk(p.name)}
    return folder, settings, assets


def _junk(name):
    # Finder and Google Drive leave these behind.
    return name.startswith(".") or name.strip() == "Icon"


def _pages(model):
    site = model["site"]
    for section in model["sections"]:
        first = section["url"] == "/"
        yield {
            "kind": "section", "section": section, "url": section["url"],
            "title": f"{site['name']} · {site['role']}" if first else f"{section['nav']} · {site['name']}",
            "description": content.plain(site["description"] if first else section["summary"] or site["description"]),
        }
    sections = {s["key"]: s for s in model["sections"]}
    for project in model["projects"]:
        yield {
            "kind": "project", "section": sections[project["section"]], "project": project, "url": project["url"],
            "title": f"{project['title']} · {site['name']}", "description": content.plain(project["summary"]),
        }
    yield {
        "kind": "missing", "section": model["sections"][0], "url": "/404.html",
        "title": f"Page not found · {site['name']}", "description": "This page doesn’t exist.",
    }


def templates(folder, files):
    """The theme's templates, with the helpers they can use."""
    def asset(name):
        digest = hashlib.sha256(files[f"assets/{name}"]).hexdigest()[:10]
        return f"/assets/{name}?v={digest}"

    env = Environment(loader=FileSystemLoader(folder), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)
    env.globals.update(asset=asset, md_path=outputs.md_path)
    env.filters.update(md=lambda t: Markup(content.html(t)), inline=lambda t: Markup(content.inline(t)))
    return env


def render(theme=LIVE_THEME, url=None):
    """The finished site as {path: bytes}, plus its header rules and the Log of notes for the editor."""
    model, log = content.load(url)
    folder, settings, files = _theme(theme)

    env = templates(folder, files)
    template = env.get_template("page.html")

    text = {}
    for page in _pages(model):
        path = page["url"].lstrip("/")
        path = path if path.endswith(".html") else f"{path}index.html"
        html = template.render(**model, page=page, json_ld=Markup(outputs.json_ld(model, page)))
        text[path] = outputs.new_tabs(html, model["site"]["url"])
    for section in model["sections"]:
        text[outputs.md_path(section["url"]).lstrip("/")] = outputs.section_md(model, section)
    for project in model["projects"]:
        text[outputs.md_path(project["url"]).lstrip("/")] = outputs.project_md(model, project)

    rules = outputs.headers(model, settings.get("csp"))
    text |= {
        "llms.txt": outputs.llms_txt(model), "llms-full.txt": outputs.llms_full(model),
        "content.json": outputs.content_json(model), "robots.txt": outputs.robots(model),
        "sitemap.xml": outputs.sitemap(model), "_headers": outputs.headers_file(rules),
        ".assetsignore": ".DS_Store\nIcon[\r]\n",
    }
    files |= {path: body.encode("utf-8") for path, body in text.items()}

    # Only pictures that a page shows are published, so a stray file in content/images/ stays here.
    base, images = model["site"]["url"], content.CONTENT / "images"
    shown = {link for _, link, _ in checks.site_links(files, base)}
    for path in sorted(images.iterdir()) if images.exists() else ():
        if f"/images/{path.name}" in shown:
            files[f"images/{path.name}"] = checks.picture(path)

    for why, issues in (("it would publish something private", checks.private_text(files, model, log)),
                        ("a draft would be published", checks.draft_leaks(files)),
                        ("it has broken links", checks.dead_links(files, base)),
                        ("its own security rules would block some of its styles", checks.blocked_styles(files, rules))):
        if issues:
            raise ContentError(f"The site was not built, because {why}:\n  - " + "\n  - ".join(issues))
    return files, rules, log


def write_review(notes):
    lines = ["# Things to check", "",
             "Assumptions made while writing the site. The build makes this list from the `review:` notes in the",
             "content files, so delete a note there once it's settled. None of this is published.", ""]
    last = None
    for file, note in notes:
        if file != last:
            lines += ([""] if last else []) + [f"## {file}", ""]
            last = file
        lines.append(f"- [ ] {note}")
    (ROOT / "REVIEW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(notes)


def print_notices(log):
    for notice in log.notices:
        print(f"Worth a look: {notice}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Build the site into dist/.")
    parser.add_argument("--theme", default=LIVE_THEME, help=f"a folder in themes/ (default: {LIVE_THEME})")
    args = parser.parse_args()
    try:
        files, _, log = render(args.theme)
    except ContentError as err:
        sys.exit(f"\n{err}\n")
    out = ROOT / ("dist" if args.theme == LIVE_THEME else f"dist-{args.theme}")
    shutil.rmtree(out, ignore_errors=True)
    for path, data in files.items():
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    count = write_review(log.review)
    print(f"Built {len(files)} files into {out.name}/. {count} {"thing" if count == 1 else "things"} to check in REVIEW.md.")
    print_notices(log)


if __name__ == "__main__":
    main()
