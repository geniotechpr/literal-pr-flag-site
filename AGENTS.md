# Instructions for AI agents

This is a website template shaped like the Puerto Rican flag. The person you're helping may not write code. Your job is to turn it into their site, do the technical steps for them and explain things in plain words.

## How to work with the person

1. Ask what the site is for: a person, a project, a business or a cause. Then ask only for what you need, a few questions at a time:
   - the name and one sentence about it
   - what the sections should be. Five match the flag best
   - links and a contact address they're happy to show in public
   - a picture for the star, or none
   - stories, projects, dates or numbers to include
   - the language of the site
2. If they gave you a resume, a document or a link, start from that and ask about the gaps.
3. Never invent facts, numbers, quotes or past jobs. Leave a section out sooner than fill it with guesses.
4. Everything on the site is public. Ask before you include a phone number, a home address, a private person's name, or a client's or employer's details.
5. Show them the preview and let them ask for changes.
6. Ask before you publish, push to a public repository, buy a domain or create an account. Never ask for passwords in the chat.

## Commands

Python 3.12 or newer. Run these from this folder. On Windows use `.venv\Scripts\python` in place of `.venv/bin/python`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python serve.py          # preview at http://127.0.0.1:4321, refreshes on save. Keeps running
.venv/bin/python build.py          # writes the site to dist/ and names the file and problem if something is wrong
.venv/bin/python check_filler.py   # lists sample content that is still there
```

## Where things are

| What | Where |
|---|---|
| Name, role, description, address, links, email, pictures, section order, footer, notes for crawlers | `content/site.yaml` |
| Text of each section | `content/sections/<name>.md` |
| Projects or stories | `content/projects/<name>.md` |
| Work history and education | `content/career/timeline.yaml` |
| Pictures for the star | `content/images/` |
| Words that must never go online | `publish-rules.yaml` |
| The design | `themes/flag/` |
| The code that builds the site | `engine/`, `build.py` |

Most sites only need changes in `content/`. Read the comments in each file before you edit it. `README.md` explains every feature.

## Rules that are easy to miss

- `sections` in `site.yaml` sets the order, and the first one is the home page. Take a name out to remove that section. Only a section called `career` shows `timeline.yaml`.
- If you remove a section or a project, also remove links to it. The build stops on dead links.
- A project's `group` has to match an `anchor` under `groups` in a section.
- Put a value in quotes if it has a colon or a `#`.
- Set `photo` and `photo_large` to `""` for a plain star. Pictures have to be JPEG, PNG, WebP or AVIF, with no location saved in them.
- Don't write `style=""` in a page. The site's security rules block it.
- Setting `language` doesn't translate the fixed words on buttons and labels. Those are in `themes/flag/`, in the `.html` and `.js` files, and in `engine/outputs.py` for the Markdown pages.
- The sample pages are plain on purpose. The only motion is the flag's own: the star spins and the stripes slide open, and both stay still for visitors who ask for less motion. Add extras only if the person asks for them.
- Don't add logos or photos unless the person may use them.
- Keep `LICENSE` and `THIRD_PARTY.md` when you share the template's code.

## Before you say it's done

1. `build.py` finishes without an error.
2. `check_filler.py` finds nothing, or only lines you can explain.
3. `url` in `site.yaml` is the site's real address, or you told the person it still has to change.
4. You looked at every page at desktop and phone widths, if you can open a browser.
5. The person has read the words and said yes.

To publish, upload what's inside `dist/` to a static host at the root of a domain. Offer one or two hosts, say what they cost after checking, and let the person sign in themselves.
