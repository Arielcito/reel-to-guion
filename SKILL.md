---
name: reel-to-guion
description: >-
  Transcribe reference videos (Instagram reels, TikToks, YouTube, or local media
  files) with Deepgram and turn them into ready-to-shoot guiones (scripts) for a
  client, preserving the original message, structure, and concepts while adapting
  only lightly to the client's voice. Use this whenever the user has a content
  plan / "tanda" of reels or a CSV/sheet of ideas with reference URLs and wants
  guiones out, or asks to "transcribir un reel", "pasar un reel a guion", "armar
  los guiones de la tanda", "transcribir el video y volcarlo en el formato",
  process an "Ideas <persona>.csv", or adapt a transcript to a client's voice
  without rewriting it. Trigger it even if the user only says "transcribe this
  video and put it in the guion format" — that is exactly this skill.
---

# Reel → Guion

Take reference videos and produce client-ready guiones (scripts) in the exact
format the client expects. The reference reels usually come from *other*
creators; the job is to repurpose proven content into the client's voice
**without distorting it**.

The pipeline is: **read the plan → transcribe each reel → adapt minimally →
render one .docx**. Three bundled scripts do the deterministic work; you do the
one part that needs judgment — the adaptation.

## Inputs this skill accepts

- A **content-plan CSV** (exported from Google Sheets) with one idea per row and
  a `Referencia` column holding reel URLs. This is the common "tanda" case.
- A **single reel URL** (Instagram / TikTok / YouTube) with no CSV.
- A **local media file** (`.mp4`, `.mov`, `.mp3`, ...).

Default scope for a CSV: **only rows that have a reel URL in `Referencia`.**
Rows without one are reported as skipped — never silently dropped.

## Setup (once)

Scripts run with `uv run`, which resolves dependencies automatically — no manual
`pip install`. `yt-dlp` and `ffmpeg` must be on PATH (they are on this machine).
The Deepgram key is read from `DEEPGRAM_API_KEY` (env var), falling back to the
skill's local `.env`. All commands below assume you `cd` into the skill dir or
use absolute paths to `scripts/`.

## Workflow

### 1. Parse the plan (CSV case)

```bash
uv run scripts/parse_plan.py "~/Downloads/plan de contenido.csv" --out work/rows.json
```

This returns `with_reference` (the rows to process: `idea`, `formato`,
`referencia`, `lugar`, `material`) and `skipped`. Tell the user how many of each
up front, e.g. *"32 filas con reel, 19 sin reel (las salto)."* If the plan is
large, confirm scope before transcribing dozens of videos.

For a single reel or local file, skip this step.

### 2. Transcribe each reel

```bash
uv run scripts/transcribe.py --url "https://www.instagram.com/reel/XXXX/" --out work/t1.json
# local file:
uv run scripts/transcribe.py --file "/path/clip.mp4" --out work/t1.json
```

Use the `paragraphs` field of the output as your base text — Deepgram already
splits it into sentences, which does most of the line-breaking work for you.

**If a download fails** (Instagram increasingly puts reels behind a login wall),
retry once with cookies, then surface it to the user rather than guessing:

```bash
uv run scripts/transcribe.py --url "..." --cookies-from-browser chrome --out work/t1.json
```

Process reels one at a time so a single bad URL doesn't sink the batch. Keep a
running list of any that failed and report them at the end.

### 3. Adapt each transcript to the client — minimally

**This is the whole point of the skill, and the step people get wrong.** Read
the adaptation rules below carefully. The output of this step is, per guion, a
`guion` string with **one sentence per line**.

### 4. Render the .docx

Assemble a JSON array (or `{"guiones": [...]}`) with one object per guion, then:

```bash
uv run scripts/build_docx.py --in work/guiones.json --out "Guiones.docx"
```

Each guion object:

```json
{
  "idea": "Nunca digas estas frases",
  "referencia": "https://www.instagram.com/reel/XXXX/",
  "formato": "POV",
  "lugar": "",
  "material": "Fondo negro mesa",
  "guion": "Primera frase.\nSegunda frase.\n\nNuevo bloque de la idea."
}
```

`idea`, `formato`, `lugar`, `material` come straight from the CSV row. `guion` is
your adapted text. `\n` = new line (next sentence); a blank line (`\n\n`)
separates beats. Inline `**bold**` is honored if you want to preserve emphasis
the original used (a lead word, a number). The script puts each guion on its own
page and renders the labels in bold with the URL as a hyperlink.

### 5. Also create it in Google Drive (when a Drive MCP is connected)

The `.docx` from step 4 is always the formatted master. **On top of that**, if
this session has a Google Drive MCP — i.e. a `create_file` tool from a Drive
server is available (commonly `mcp__claude_ai_Google_Drive__create_file`, or any
`mcp__…Google_Drive…__create_file`) — create the guion directly in the user's
Drive as a native Google Doc. If no such tool exists, skip this silently and just
deliver the `.docx`.

Get the plain-text rendering and upload it as `text/plain` — Drive auto-converts
`text/plain` into a native Google Doc:

```bash
uv run scripts/build_docx.py --in work/guiones.json --out "Guiones.docx" --text-out work/guiones.txt
```

Then call the Drive `create_file` tool with:
- `title`: a clear name, e.g. the tanda or the single guion's idea.
- `contentMimeType`: `text/plain`  (this is what triggers the conversion to a Doc)
- `textContent`: the contents of `work/guiones.txt`
- `parentId` (optional): if the user names a target folder, find its id with the
  Drive `search_files` tool (`title contains 'Folder name' and mimeType contains 'folder'`)
  and pass it. Otherwise it lands in My Drive root.

Report the Doc link back: `https://docs.google.com/document/d/<id>/edit`.

**Why text/plain, and the tradeoff:** uploading the `.docx` bytes would keep the
bold labels, but Drive's `create_file` only auto-converts `text/plain`→Doc and
`text/csv`→Sheet (HTML and docx are stored as files, not converted), and inlining
a base64 docx is impractical for batches. So the Google Doc preserves everything
that matters — the labels, the URL (Docs auto-links it), and one sentence per
line — but **not** the bold styling. That's why the local `.docx` stays the
formatted master; if the user wants the bold version in Drive, they can drag the
`.docx` into Drive and it converts to a formatted Doc.

## The adaptation rules (read this)

The reference reels already work — they have a hook, an order, a payoff. The
client is paying us to **reuse that proven structure in their voice**, not to get
a fresh essay. When an AI "improves" a transcript it quietly destroys the thing
that made it worth copying. So treat the transcript as close to sacred and change
as little as possible.

**Keep, verbatim where you can:**

- The **hook / opening line** — the first sentence is what stops the scroll.
- The **structure and order** — same beats, same sequence, same number of items
  in a list. If the original has 5 points, the guion has those same 5 points in
  the same order. Don't merge, reorder, add, or drop points.
- The **concepts, examples, names, and numbers** — Nietzsche stays Nietzsche, "un
  8" stays "un 8". Don't swap examples for ones you think are better.
- The **length and rhythm** — roughly the same word count. Don't pad or compress.
- The **punchlines** — leave the closing/payoff lines intact.

**Change only what ties the script to the original creator (the "adaptado un
poco al cliente" part):**

- First-person identity and the sign-off / CTA → the client's. When the original
  reel closes with the creator's own call-to-action, replace it with the client's
  standard closer. Get the client's name and their canonical closing line from the
  user's request — most creators have a fixed sign-off they always use (e.g.
  *"Si quieres mejorar tu comunicación y oratoria, mi nombre es <Cliente>, sígueme
  aquí."*). If you don't know the client's CTA, ask rather than guess.
  **But only swap a closer that already exists.** If the reel has no spoken
  CTA/sign-off (many list reels just end on the last item), do **not** append one
  — inventing a closing the original didn't have is exactly the kind of addition
  that breaks fidelity. End the guion where the reel ends.
- Obvious regionalisms that would sound off in the client's mouth — adjust the
  word, keep the meaning. Don't regionalize wholesale.
- Clean up transcription artifacts: filler ("eh", "este"), false starts,
  duplicated words, broken punctuation. This is cleanup, not rewriting.

**Then format:** one sentence per line, a blank line between beats. That's the
"separar cada frase en una linea para que sea fácil de leer" rule — it makes the
guion easy to read on camera.

When in doubt, change less. If you're tempted to reword a sentence "to make it
flow better," don't — that's exactly the over-editing the client complained
about. A good guion here should read like the original transcript, cleaned up and
re-voiced for the client, not like your paraphrase of it.

### Example

Reference transcript (raw, from Deepgram):
> "hay 4 tipos de personas de las que deberías aceptar consejos eh primero
> alguien que ya ha construido lo que tú quieres si no lo han hecho no pueden
> enseñarte el camino segundo alguien que ha fracasado pero siguió adelante"

Guion (adapted minimally, one sentence per line):
> Solo hay 4 tipos de personas de las que deberías aceptar consejos.
> Primero, alguien que ya ha construido lo que tú quieres.
> Si no lo han hecho, no pueden enseñarte el camino.
> Segundo, alguien que ha fracasado pero siguió adelante.

Note what stayed: "4 tipos", "Primero/Segundo", the exact reasoning. Note what
changed: filler removed, punctuation fixed, sentences split per line. Nothing was
"improved."

## Output format (matches the client's Google Doc)

```
IDEA : <idea central>
REFERENCIA :
<url, as a hyperlink>

FORMATO : <formato>

LUGAR : <ubicación>
MATERIAL : <notas>

<guion — one sentence per line, blank lines between beats>
```

`build_docx.py` produces exactly this, one guion per page, in a single `.docx`.

## Reporting back

When done, give the user a short table: orden / idea / formato / referencia /
transcrito (sí·no), plus the list of any reels that couldn't be downloaded and
any rows skipped for having no reel. Then point them to the `.docx`.
