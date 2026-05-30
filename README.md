# reel-to-guion

Skill de Claude Code que transcribe videos de referencia (reels de Instagram,
TikToks, YouTube o archivos locales) con Deepgram y los vuelca en **guiones**
listos para grabar, en el formato del cliente — conservando el mensaje, la
estructura y los conceptos del original y adaptando **solo lo mínimo** a la voz
del cliente.

Pensada para "tandas": un CSV/planilla de ideas con URLs de referencia entra,
un `.docx` con todos los guiones sale.

## Requisitos

- **Claude Code** (la skill vive en `~/.claude/skills/`).
- **uv** — corre los scripts y resuelve dependencias solo (no hace falta `pip`).
  `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **yt-dlp** y **ffmpeg** — para bajar y extraer el audio de los reels.
  `brew install yt-dlp ffmpeg`
- Una **API key de Deepgram** (tier gratis sirve): https://console.deepgram.com/

## Instalación

```bash
# 1. Cloná dentro de tu carpeta de skills (el nombre del dir importa)
git clone <URL-DEL-REPO> ~/.claude/skills/reel-to-guion

# 2. Configurá tu key de Deepgram (no se sube a git)
cd ~/.claude/skills/reel-to-guion
cp .env.example .env
#   editá .env y pegá tu key:  DEEPGRAM_API_KEY=tu_key_aca
```

Listo. Abrí Claude Code y la skill se activa sola cuando pidas guiones.
(Alternativa a la `.env`: exportar `DEEPGRAM_API_KEY` en tu shell.)

## Uso

Pedíselo a Claude en lenguaje natural, por ejemplo:

- *"Armame los guiones de la tanda, el CSV está en `~/Downloads/Ideas.csv`"*
  → procesa todas las filas que tengan reel en la columna `Referencia` y
  devuelve un solo `.docx`.
- *"Transcribí este reel y pasalo a guion: `https://www.instagram.com/reel/...`"*
- También acepta un archivo de video local (`.mp4`, `.mov`, ...).

## Cómo funciona

`scripts/parse_plan.py` (CSV → filas con reel) → `scripts/transcribe.py`
(yt-dlp + ffmpeg + Deepgram) → adaptación mínima (la hace el modelo siguiendo
las reglas de `SKILL.md`) → `scripts/build_docx.py` (un `.docx` con el formato
IDEA / REFERENCIA / FORMATO / LUGAR / MATERIAL + cuerpo, una frase por línea).

La regla central está en `SKILL.md`: **no reescribir**. Se conserva hook,
estructura, orden, conteo de listas, ejemplos y números; solo se cambia la
identidad/CTA del creador original, regionalismos puntuales y muletillas.

## Google Drive (opcional)

Si tenés un **MCP de Google Drive conectado** en tu sesión de Claude, la skill
además crea el guion directamente en tu Drive como Google Doc nativo (vos pedís
la carpeta destino, o cae en Mi unidad). El `.docx` local sigue siendo el master
con formato; el Doc de Drive conserva el contenido, las etiquetas y una frase por
línea, pero no el **negrita** (limitación de la conversión `text/plain`→Doc de
Drive). Si querés el formato completo en Drive, arrastrá el `.docx` y Drive lo
convierte a Doc con negritas.

## Notas

- La mayoría de los reels públicos bajan sin login. Si alguno cae en un muro de
  login, reintentá con cookies del browser:
  `--cookies-from-browser chrome` (la skill lo documenta).
- El CSV de ejemplo en `evals/files/` muestra el formato de planilla esperado.

## Seguridad

La API key vive solo en tu `.env` local, que está en `.gitignore` y **nunca**
se sube. Cada persona del team usa su propia key.
