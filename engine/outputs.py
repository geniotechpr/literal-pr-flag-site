"""The versions of the site that agents and crawlers read. Independent of the theme."""

import json
import re
from xml.sax.saxutils import escape

from .content import JOB, PROJECT, SECTION, SITE, plain, public, without_anchors

_LINK = re.compile(r"\]\((/[^)\s]*)\)")
_OUTSIDE = re.compile(r'<a [^>]*?href="https?://[^>]*>')


def _join(blocks):
    return "\n\n".join(b.strip() for b in blocks if b and b.strip()) + "\n"


def md_path(url):
    return f"{url}index.md"


def new_tabs(page, base):
    """The page with links to other sites opening in a new tab. Links within the site stay in the same one."""
    def mark(match):
        tag = match[0]
        if "target=" in tag or re.search(rf'href="{re.escape(base)}(?=[/"#?])', tag):
            return tag
        tag = tag.replace(' rel="', ' rel="noopener ') if ' rel="' in tag else tag.replace("<a ", '<a rel="noopener" ', 1)
        return tag.replace("<a ", '<a target="_blank" ', 1)
    return _OUTSIDE.sub(mark, page)


def _absolute(text, site):
    """Point site links at the Markdown version, with the full address."""
    def swap(match):
        path = match[1]
        return f"]({site['url']}{md_path(path) if path.endswith('/') else path})"
    return _LINK.sub(swap, text)


def _links_line(site):
    return ", ".join(f"[{link['text'] or link['label']}]({link['url']})" for link in site["links"])


def _sentence(text):
    return text.rstrip(".") + "."


def _job_now(model):
    """The current title and employer, always from the same job."""
    job = next((j for j in model["timeline"] if not j["education"]), None)
    if not job:
        return model["site"]["role"], None
    return job["title"] or job["roles"][0]["title"], job


def _byline(model, url):
    """Says whose page this is and where it lives, for an agent that sees only this page."""
    site = model["site"]
    title, job = _job_now(model)
    who = f"{site['name']}, {title}" + (f" at {job['company']}" if job else "")
    return f"By {who}. This page: {site['url']}{url} · All pages: [llms.txt]({site['url']}/llms.txt)"


def _rows(section, site):
    lines = []
    for row in section["rows"]:
        text = _links_line(site) if row["links"] else row["text"]
        lines.append(f"- **{row['label']}**: {text}")
    return "\n".join(lines)


def _career(model, section):
    out = []
    for title, jobs in ((section["timeline_title"], [j for j in model["timeline"] if not j["education"]]),
                        (section["education_title"], [j for j in model["timeline"] if j["education"]])):
        if jobs:
            out.append(f"## {title}")
        for job in jobs:
            company = f"[{job['company']}]({job['url']})" if job["url"] else job["company"]
            out.append(f"### {job['title'] + ', ' if job['title'] else ''}{company} ({job['dates']})")
            out.append("\n".join(f"- {r['title']}: {r['dates']}" for r in job["roles"]))
            out += [job["note"], job["text"], "\n".join(f"- **{m['value']}** {m['label']}" for m in job["metrics"]),
                    "\n".join(f"- **{h['label']}**: {h['text']}" for h in job["highlights"])]
        if title == section["timeline_title"] and section["lessons"]:
            out += [f"## {section['lessons_title']}", "\n".join(f"- {x}" for x in section["lessons"])]
    return out


def _outside(project):
    return f"[{project['link']['label']}]({project['link']['url']})"


def _project_line(project):
    """One line per project, with the credit and the results, which a person sees on the project's own page."""
    role = f" Role: {_sentence(project['role'])}" if project["role"] else ""
    results = "; ".join(f"{m['value']} {m['label']}" for m in project["metrics"])
    return (f"- [{project['title']}]({project['url']}) ({project['kind']}): {project['summary']}{role}"
            + (f" Results: {results}." if results else "") + (f" {_outside(project)}." if project["link"] else ""))


def section_md(model, section):
    site, first = model["site"], section["url"] == "/"
    blocks = [f"# {site['name']}" if first else f"# {section['headline']}"]
    if first:
        blocks += [f"> {site['description']}", _byline(model, section["url"]), f"## {section['headline']}"]
    else:
        blocks.append(_byline(model, section["url"]))
    blocks += [section["lead"], without_anchors(section["body"]), _rows(section, site)]
    for group in section["groups"]:
        blocks += [f"## {group['title']}", "\n".join(_project_line(p) for p in group["projects"])]
    if section["key"] == "career":
        blocks += _career(model, section)
    return _absolute(_join(blocks), site)


def project_md(model, project):
    facts = [f"- **Type**: {project['kind']}"]
    for key, label in (("year", "Year"), ("role", "My role")):
        if project[key]:
            facts.append(f"- **{label}**: {project[key]}")
    facts += [f"- **{m['value']}** {m['label']}" for m in project["metrics"]]
    if project["tools"]:
        facts.append(f"- **Tools**: {', '.join(project['tools'])}")
    if project["link"]:
        facts.append(f"- **Link**: {_outside(project)}")
    blocks = [f"# {project['title']}", f"> {project['summary']}", _byline(model, project["url"]), "\n".join(facts),
              without_anchors(project["body"])]
    return _absolute(_join(blocks), model["site"])


def llms_txt(model):
    """Follows llmstxt.org v2.1: H1, blockquote, notes, then H2 sections of links."""
    site = model["site"]
    base = site["url"]
    out = [f"# {site['name']}", f"> {site['description']}"]
    facts = [f"{label}: {value}." for label, value in (
        ("Based in", site["location"]), ("From", site["origin"]),
        ("Languages", " and ".join(site["languages"].values())), ("Public profiles", _links_line(site))) if value]
    out.append(" ".join(facts))
    notes = ["Every page has a Markdown version. Add `index.md` to the page address.", *site["agents"]["notes"]]
    out.append("Notes for agents:\n\n" + "\n".join(f"- {note}" for note in notes))
    out += ["## Pages", "\n".join(
        f"- [{s['nav']}]({base}{md_path(s['url'])}): {plain(s['summary']) or s['headline']}" for s in model["sections"])]
    if model["projects"]:
        out += ["## Projects", "\n".join(
            f"- [{p['title']}]({base}{md_path(p['url'])}): {plain(p['summary'])}" for p in model["projects"])]
    out += ["## Everything at once", "\n".join([
        f"- [Full text]({base}/llms-full.txt): every page above in one Markdown file",
        f"- [Structured data]({base}/content.json): the same content as JSON",
    ])]
    return _absolute(_join(out), site)


def llms_full(model):
    pages = [section_md(model, s) for s in model["sections"]] + [project_md(model, p) for p in model["projects"]]
    return "\n---\n\n".join(pages)


def content_json(model):
    """Everything on the site as data. public() lets through only the settings listed in content.py."""
    site = public(model["site"], SITE)

    def section(s):
        out = {"url": s["url"], **public(s, SECTION), "body": without_anchors(s["body"])}
        # Titles for blocks this section doesn't have would only confuse a reader.
        shown = {"lessons_title": s["lessons"],
                 "timeline_title": s["key"] == "career",
                 "education_title": s["key"] == "career"}
        out = {k: v for k, v in out.items() if shown.get(k, True)}
        if s["rows"]:
            out["rows"] = [{"label": r["label"], **({"links": site.get("links", [])} if r["links"] else {"text": r["text"]})}
                           for r in s["rows"]]
        return out

    data = {
        "site": site,
        "sections": [section(s) for s in model["sections"]],
        "projects": [{"url": p["url"], **public(p, PROJECT), "body": without_anchors(p["body"])} for p in model["projects"]],
        "timeline": [public(j, JOB) for j in model["timeline"]],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def json_ld(model, page):
    site = model["site"]
    title, job = _job_now(model)
    tools = [plain(t) for p in model["projects"] for t in p["tools"]]
    person = {
        "@type": "Person", "@id": f"{site['url']}/#person", "name": site["name"], "url": f"{site['url']}/",
        "jobTitle": title, "description": plain(site["description"]), "knowsLanguage": list(site["languages"]),
        "knowsAbout": list(dict.fromkeys(tools)),
        "sameAs": [link["url"] for link in site["links"] if link["url"].startswith("http")],
    }
    schools = [j for j in model["timeline"] if j["education"]]
    if job:
        person["worksFor"] = {"@type": "Organization", "name": job["company"]} | ({"url": job["url"]} if job["url"] else {})
    if schools:
        person["alumniOf"] = [{"@type": "CollegeOrUniversity", "name": s["company"]} for s in schools]
    graph = [person]
    if page["kind"] == "project":
        project = page["project"]
        graph.append({
            "@type": "Article", "headline": project["title"], "description": plain(project["summary"]),
            "url": site["url"] + project["url"], "author": {"@id": person["@id"]}, "keywords": [plain(tool) for tool in project["tools"]],
        } | ({"citation": project["link"]["url"]} if project["link"] else {}))
    else:
        graph.append({"@type": "WebSite", "name": site["name"], "url": f"{site['url']}/", "author": {"@id": person["@id"]}})
    text = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return text.replace("<", "\\u003c")


def robots(model):
    site = model["site"]
    signal = site["agents"]["content_signal"]
    lines = ["User-agent: *"] + ([f"Content-Signal: {signal}"] if signal else []) + ["Allow: /", ""]
    return "\n".join([*lines, f"Sitemap: {site['url']}/sitemap.xml", ""])


def sitemap(model):
    urls = [s["url"] for s in model["sections"]] + [p["url"] for p in model["projects"]]
    rows = "\n".join(f"  <url><loc>{escape(model['site']['url'] + u)}</loc></url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}\n</urlset>\n')


def headers(model, csp):
    """Cloudflare's _headers file. The local preview applies the same rules."""
    policy = {
        "default-src": ["'self'"], "base-uri": ["'self'"], "form-action": ["'none'"],
        "frame-ancestors": ["'none'"], "object-src": ["'none'"],
    }
    for name, extra in (csp or {}).items():
        policy[name] = ["'self'", *extra]
    rules = {"/*": {
        "Content-Security-Policy": "; ".join(f"{k} {' '.join(v)}" for k, v in policy.items()),
        "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "X-Content-Type-Options": "nosniff",
    }}
    for url in [s["url"] for s in model["sections"]] + [p["url"] for p in model["projects"]]:
        rules[url] = {"Link": f'<{md_path(url)}>; rel="alternate"; type="text/markdown", </llms.txt>; rel="describedby"'}
        rules[md_path(url)] = {
            "Content-Type": "text/markdown; charset=utf-8",
            "Link": f'<{model["site"]["url"]}{url}>; rel="canonical", </llms.txt>; rel="describedby"',
        }
    for path in ("/llms.txt", "/llms-full.txt"):
        rules[path] = {"Content-Type": "text/plain; charset=utf-8"}
    rules["/content.json"] = {"Access-Control-Allow-Origin": "*"}
    if len(rules) > 100:
        raise ValueError("Cloudflare allows 100 header rules. Group the Markdown rules before adding more pages.")
    return rules


def headers_file(rules):
    return "\n".join(f"{path}\n" + "".join(f"  {k}: {v}\n" for k, v in values.items()) for path, values in rules.items())
