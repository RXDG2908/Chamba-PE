"""Arma EXPO/idea-proyecto.html y EXPO/idea-proyecto.pdf desde idea-plantilla.html.

Uso, desde la raíz del repo:  venv\\Scripts\\python.exe EXPO/fuente/armar.py [PR unidos]

- Inserta las capturas de docs/capturas (JPEG) dentro del HTML.
- Copia los fragmentos de código EXACTOS del repositorio (archivo y líneas), así lo que se
  muestra es lo que hay en el repo al armar.
- Cuenta en git los commits de main con Claude como coautor.
- Imprime el PDF con pdf.mjs (?pdf: cada diapositiva en su estado final, una por página).
"""
import base64, io, json, subprocess, sys
from pathlib import Path
from PIL import Image

repo = Path(__file__).resolve().parents[2]
tpl = Path(__file__).with_name('idea-plantilla.html')
PR_UNIDOS = sys.argv[1] if len(sys.argv) > 1 else '87'  # gh pr list --state merged --limit 300 --json number -q length

img = {}
for png in sorted((repo / 'docs' / 'capturas').glob('*.png')):
    im = Image.open(png).convert('RGB')
    w = 1280 if png.stem.startswith('web') else 720
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=80, optimize=True, progressive=True)
    img[png.stem] = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()

CODE = [
    dict(title='Búsqueda por cobertura', short='servicios/busqueda.py', file='backend/django/servicios/busqueda.py', start=14, end=27, lang='py', hot=[15, 22],
         what='Solo devuelve prestadores <b>disponibles y verificados</b> del rubro cuyo <b>radio cubre al cliente</b>, ordenados del más cercano al más lejano. La distancia es Haversine sobre la esfera (<span class="src">servicios/distancias.py</span>).',
         test='<b>21 pruebas</b>: 12 de precisión del radio en Lima, Tumbes y Tacna con puntos generados aparte (el borde de 5 km entra, 5,05 km no) y 9 de disponibilidad. Con 500 prestadores tarda 32,5 ms.'),
    dict(title='Puntaje de la recomendación', short='ia/recomendacion.py', file='backend/django/ia/recomendacion.py', start=73, end=84, lang='py', hot=[77, 78],
         what='El puntaje de 0 a 100: <b>50 % cercanía + 35 % calificación bayesiana + 15 % disponibilidad</b>, y el tiempo estimado de llegada. Los pesos están arriba del archivo (línea 23).',
         test='<b>13 pruebas</b> en <span class="src">ia/tests.py</span> (fórmula, empates, filtros) y 7 cruzadas con 300 prestadores ficticios contra la fórmula calculada aparte.'),
    dict(title='Dígito de control del DNI', short='verificacion/mrz.py', file='backend/django/verificacion/mrz.py', start=29, end=39, lang='py', hot=[39],
         what='La zona MRZ del DNI trae <b>4 dígitos de control</b> (norma ICAO 9303): cada carácter vale un número, se multiplica por 7, 3, 1 y se toma el módulo 10. Si no cuadra, el OCR leyó mal.',
         test='<b>62 pruebas</b>: 45 de la lectura y validación del DNI y 17 con fotos de celular inclinadas, pequeñas, oscuras o al revés.'),
    dict(title='Decisión facial', short='verificacion/facial.py', file='backend/django/verificacion/facial.py', start=144, end=154, lang='py', hot=[148, 150, 152],
         what='Con la similitud de OpenCV SFace decide: <b>&lt; 0,25 rechazado</b>, <b>0,25–0,45 revisión manual</b>, <b>≥ 0,45 verificado</b> solo si el DNI también salió validado.',
         test='<b>24 pruebas</b> en <span class="src">test_facial.py</span>, con un comparador falso para cada caso y los umbrales cambiados por configuración.'),
    dict(title='Spring lee la sesión de Django', short='usuarios/SesionDjango.java', file='backend/spring/src/main/java/pe/tecsup/chambape/usuarios/SesionDjango.java', start=61, end=69, lang='java', hot=[66],
         what='La web inicia sesión una sola vez en Django y <b>Spring reconoce esa misma cookie</b>: lee la tabla <span class="src">django_session</span> y verifica la firma HMAC igual que Django.',
         test='<b>85 pruebas</b> de Spring en verde y <b>291 de 291</b> respuestas idénticas entre Django y Spring en la prueba de paridad.'),
    dict(title='ViewModel de solicitudes', short='ui/viewmodel/SolicitudesViewModel.kt', file='app-movil/app/src/main/java/pe/tecsup/chambape/ui/viewmodel/SolicitudesViewModel.kt', start=25, end=45, lang='kt', hot=[29, 30],
         what='MVVM en la app: la pantalla solo observa <b>uiState</b>; el ViewModel pide los datos al repositorio en una corrutina y maneja carga y error. Son 11 ViewModel, uno por archivo.',
         test='<b>80 pruebas unitarias</b> en la app, entre ellas las de los ViewModel del chat y de la sesión.'),
]
for c in CODE:
    lines = (repo / c['file']).read_text(encoding='utf-8').splitlines()
    c['lines'] = lines[c['start'] - 1:c['end']]
    del c['end']


def git(*a):
    return subprocess.run(['git', '-C', str(repo), *a], capture_output=True, text=True, encoding='utf-8').stdout


cuerpos = git('log', 'main', '--no-merges', '--format=%B%x00').split('\x00')
total = len([b for b in cuerpos if b.strip()])
con_ia = len([b for b in cuerpos if 'co-authored-by: claude' in b.lower()])

html = tpl.read_text(encoding='utf-8')
for k, v in {'__IMG_JSON__': json.dumps(img), '__CODE_JSON__': json.dumps(CODE, ensure_ascii=False),
             '__AI_N__': str(con_ia), '__AI_T__': str(total), '__AI_PCT__': f'{100 * con_ia / total:.1f}',
             '__PR__': PR_UNIDOS}.items():
    assert k in html, k
    html = html.replace(k, v)
out = repo / 'EXPO' / 'idea-proyecto.html'
out.write_text(html, encoding='utf-8')
print('commits', total, 'con IA', con_ia, '| escrito', out, len(html))

# PDF con el Chromium de Playwright: espera las fuentes antes de imprimir.
subprocess.run(['node', str(Path(__file__).with_name('pdf.mjs'))], check=True, timeout=180)
