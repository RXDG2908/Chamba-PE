"""Arma las presentaciones de EXPO y sus PDF.

Uso, desde la raíz del repo:  venv\\Scripts\\python.exe EXPO/fuente/armar.py

- idea-plantilla.html    -> EXPO/idea-proyecto.html  y .pdf
- android-plantilla.html -> EXPO/app-android.html    y .pdf
- Inserta las capturas de docs/capturas (JPEG) dentro del HTML, así funciona sin internet.
- Las cifras de pruebas de la app salen de los resultados de Gradle
  (app-movil/app/build/test-results/testDebugUnitTest); si no existen, cuenta las pruebas definidas.
- Imprime cada PDF con pdf.mjs (?pdf: cada diapositiva en su estado final, una por página).
"""
import base64, io, json, re, subprocess
from datetime import date
from pathlib import Path
from PIL import Image

repo = Path(__file__).resolve().parents[2]
aqui = Path(__file__).parent

img = {}
for png in sorted((repo / 'docs' / 'capturas').glob('*.png')):
    im = Image.open(png).convert('RGB')
    w = 1280 if png.stem.startswith('web') else 720
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=80, optimize=True, progressive=True)
    img[png.stem] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()


def pruebas_android():
    """Pruebas de la app por grupo: (total, viewmodel, servidor, reglas, nota)."""
    res = repo / 'app-movil' / 'app' / 'build' / 'test-results' / 'testDebugUnitTest'
    grupos = {'vm': 0, 'api': 0, 'otras': 0}
    xmls = sorted(res.glob('TEST-*.xml'))
    if xmls:
        fallas = 0
        for x in xmls:
            cab = re.search(r'<testsuite name="([^"]+)" tests="(\d+)" skipped="(\d+)" failures="(\d+)" errors="(\d+)"', x.read_text(encoding='utf-8'))
            nombre, n = cab.group(1), int(cab.group(2))
            fallas += int(cab.group(4)) + int(cab.group(5))
            grupo = 'vm' if nombre.endswith('ViewModelTest') else 'api' if '.data.' in nombre else 'otras'
            grupos[grupo] += n
        fecha = date.fromtimestamp(max(x.stat().st_mtime for x in xmls))
        total = sum(grupos.values())
        nota = (f'Las {total} pasan, corridas con Gradle el {fecha.day} de {["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"][fecha.month-1]}.'
                if not fallas else f'{fallas} de {total} fallaron en la última corrida.')
    else:
        for f in (repo / 'app-movil' / 'app' / 'src' / 'test').rglob('*Test.kt'):
            n = len(re.findall(r'@Test\b', f.read_text(encoding='utf-8')))
            grupos['vm' if f.stem.endswith('ViewModelTest') else 'api' if '/data/' in f.as_posix() else 'otras'] += n
        total = sum(grupos.values())
        nota = 'Pruebas definidas en el proyecto.'
    return total, grupos['vm'], grupos['api'], grupos['otras'], nota


total, vm, api, otras, nota = pruebas_android()
valores = {
    'idea': {'__IMG_JSON__': json.dumps(img)},
    'android': {'__IMG_JSON__': json.dumps(img), '__ANDROID_TESTS__': str(total), '__VM_TESTS__': str(vm),
                '__API_TESTS__': str(api), '__OTRAS_TESTS__': str(otras), '__TESTS_NOTA__': nota},
}
salidas = {'idea': 'idea-proyecto', 'android': 'app-android'}

for clave, nombre in salidas.items():
    html = (aqui / f'{clave}-plantilla.html').read_text(encoding='utf-8')
    for k, v in valores[clave].items():
        assert k in html, (clave, k)
        html = html.replace(k, v)
    out = repo / 'EXPO' / f'{nombre}.html'
    out.write_text(html, encoding='utf-8')
    print('escrito', out.name, len(html))
    # PDF con Playwright: espera las fuentes antes de imprimir.
    subprocess.run(['node', str(aqui / 'pdf.mjs'), nombre], check=True, timeout=180)
print('pruebas Android:', total, f'(ViewModel {vm}, servidor {api}, reglas {otras})')
