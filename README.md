# literal-pr-flag-site

A website that is literally the Puerto Rican flag. It hangs vertically, the triangle is the header and each stripe is a section that opens when you pick it.

The words live in `content/` and the look lives in `themes/`. The build turns them into plain files you can host anywhere. Everything in `content/` is short filler about a cotorra puertorriqueña who doesn't exist.

## Make it yours with an AI agent

You don't need to know how to code. Use an AI agent that can work with files on your computer, such as Claude Code, Codex or Cursor.

1. Download this folder and unzip it.
2. Open the folder in your agent.
3. Paste this and fill in the first line:

```text
I want to turn this template into a website for: (you, your project or your business)

Read AGENTS.md first. I don't write code, so do the technical steps for me and explain things in plain words. Ask me what you need to know, a few questions at a time. Don't make up facts about me. Replace all of the sample content, show me a preview and ask me before you publish anything.
```

It helps to add your resume, a few notes or a link to something you've already written. Everything on the site will be public, so leave out anything you want to keep private.

The agent's instructions are in `AGENTS.md`, a file name many agents look for by themselves. `CLAUDE.md` points to the same file.

## Start by hand

You need Python 3.12 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python serve.py
```

Open http://127.0.0.1:4321. The page refreshes when you save a file. If something is wrong in a file, the page tells you which file and what to fix.

## What to change

1. Edit `content/site.yaml`: name, role, description, links, email and `url`, which is your site's address.
2. Replace the two cotorra pictures in `content/images/` and write their exact names in `site.yaml`. Or set `photo` and `photo_large` to `""` for a plain star.
3. Rewrite the five files in `content/sections/` and the jobs in `content/career/timeline.yaml`.
4. Replace `sample-project.md` in `content/projects/`.
5. Remake the tab icons and the link preview in `themes/flag/assets/` if you want your own: `favicon-32.png`, `favicon-96.png` and `og.png`.
6. Add anything you never want online to `publish-rules.yaml`.
7. Run `.venv/bin/python check_filler.py` to see what sample content is left.

| To change | Edit |
|---|---|
| Name, links, photo, section order | `content/site.yaml` |
| The text of a section | `content/sections/<name>.md` |
| A project | `content/projects/<name>.md` |
| Work history and education | `content/career/timeline.yaml` |

- **Sections:** the order in `sections` is the order on the site. The flag has five stripes, so five sections match it best. The design takes two to eight.
- **Projects:** copy `sample-project.md`. `group` picks the heading it goes under and `order` sets its place there. `draft: true` keeps it off the site. If you publish the folder itself, people can still read your drafts there.
- **Links:** write `[the words](https://address)`. Links to other sites open in a new tab. The build stops on a link to a page of yours that doesn't exist.
- **Headers:** every header has its own address, like `/work/#projects`. The part after the `#` is saved as `{#result}` or `anchor:` so it survives when you reword the header.
- **Notes to yourself:** a `review:` list in a content file is never published. The build collects them in `REVIEW.md`, which git ignores.
- **Colons:** if a value contains a colon or a `#`, put it in quotes.

## Build and publish

```bash
.venv/bin/python build.py
```

The site is in `dist/`. Upload that folder to any static host, at the root of a domain. The build also writes a `_headers` file with security rules for hosts that read it, such as Cloudflare and Netlify. On another host, copy those rules into its settings.

Every build also makes files for AI agents from the same content: `llms.txt`, `llms-full.txt`, `content.json` and a Markdown version of each page. `agents` in `site.yaml` sets what crawlers may do.

## Another design

A theme is a folder in `themes/` with a `page.html` template and an `assets/` folder. `themes/starter` shows every piece of content with almost no styling. Copy it to begin a new look:

```bash
cp -R themes/starter themes/mynew
.venv/bin/python serve.py --theme mynew --port 4322
```

To make it the real site, set `LIVE_THEME` at the top of `build.py`.

## License

MIT. See `LICENSE`, and `THIRD_PARTY.md` for the fonts and packages.
