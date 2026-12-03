"""Arma EXPO/idea-proyecto.html y EXPO/idea-proyecto.pdf desde idea-plantilla.html.

Uso, desde la raíz del repo:  venv\\Scripts\\python.exe EXPO/fuente/armar.py

- Inserta las capturas de docs/capturas (JPEG) dentro del HTML, así funciona sin internet.
- Imprime el PDF con pdf.mjs (?pdf: cada diapositiva en su estado final, una por página).
"""
import base64, io, json, subprocess
from pathlib import Path
from PIL import Image

repo = Path(__file__).resolve().parents[2]
tpl = Path(__file__).with_name('idea-plantilla.html')

img = {}
for png in sorted((repo / 'docs' / 'capturas').glob('*.png')):
    im = Image.open(png).convert('RGB')
    w = 1280 if png.stem.startswith('web') else 720
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=80, optimize=True, progressive=True)
    img[png.stem] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()

html = tpl.read_text(encoding='utf-8')
assert '__IMG_JSON__' in html
html = html.replace('__IMG_JSON__', json.dumps(img))
out = repo / 'EXPO' / 'idea-proyecto.html'
out.write_text(html, encoding='utf-8')
print('escrito', out, len(html))

# PDF con Playwright: espera las fuentes antes de imprimir.
subprocess.run(['node', str(Path(__file__).with_name('pdf.mjs'))], check=True, timeout=180)
