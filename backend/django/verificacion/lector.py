"""Lector del DNI detrás de una interfaz, para poder cambiar EasyOCR por otro motor."""
import io

# Zona del anverso donde está la foto del titular, como fracción de la imagen.
ZONA_FOTO = (0.03, 0.22, 0.34, 0.85)  # izquierda, arriba, derecha, abajo
CARACTERES_MRZ = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<'

# Preparación de fotos de celular (impedimento 24): enderezar, ampliar y subir el contraste.
ANCHO_MINIMO = 1600       # por debajo, la MRZ sale con letras de pocos píxeles
ANCHO_AMPLIADO = 1800
ANGULO_MAXIMO = 15        # grados que se buscan a cada lado
PASO_ANGULO = 0.5
RANGO_MINIMO = 200        # diferencia entre el gris claro y el oscuro de una foto con buena luz


def angulo_inclinacion(gris):
    """Grados que hay que girar la imagen (PIL, antihorario) para dejar las líneas rectas.

    Gira una copia chica en blanco y negro y se queda con el ángulo en que las filas de texto
    quedan más marcadas (perfil de proyección): con las líneas rectas, las filas pasan de mucha
    tinta a nada de golpe.
    """
    import numpy as np
    from PIL import Image

    chica = gris.copy()
    chica.thumbnail((700, 700))
    pixeles = np.asarray(chica, dtype=np.float32)
    tinta = Image.fromarray(((pixeles < pixeles.mean() - pixeles.std() * 0.5) * 255).astype(np.uint8))
    mejor, mejor_puntaje = 0.0, -1.0
    pasos = int(ANGULO_MAXIMO / PASO_ANGULO)
    for i in range(-pasos, pasos + 1):
        angulo = i * PASO_ANGULO
        filas = np.asarray(tinta.rotate(angulo, expand=True, fillcolor=0), dtype=np.float32).sum(axis=1)
        puntaje = float(np.sum(np.diff(filas) ** 2))
        if puntaje > mejor_puntaje:
            mejor, mejor_puntaje = angulo, puntaje
    return mejor


def preparar_foto(imagen):
    """Foto enderezada, ampliada y con contraste (PNG), o None si no le hace falta nada."""
    import numpy as np
    from PIL import Image, ImageOps

    foto = ImageOps.exif_transpose(Image.open(io.BytesIO(imagen))).convert('L')
    angulo = angulo_inclinacion(foto)
    claro, oscuro = np.percentile(np.asarray(foto), [99, 1])
    if abs(angulo) < PASO_ANGULO and foto.width >= ANCHO_MINIMO and claro - oscuro >= RANGO_MINIMO:
        return None
    if abs(angulo) >= PASO_ANGULO:
        foto = foto.rotate(angulo, expand=True, fillcolor=255, resample=Image.BICUBIC)
    if foto.width < ANCHO_MINIMO:
        foto = foto.resize((ANCHO_AMPLIADO, round(foto.height * ANCHO_AMPLIADO / foto.width)), Image.LANCZOS)
    foto = ImageOps.autocontrast(foto, cutoff=1)
    salida = io.BytesIO()
    foto.save(salida, 'PNG')
    return salida.getvalue()


def girar_180(imagen):
    from PIL import Image, ImageOps

    foto = ImageOps.exif_transpose(Image.open(io.BytesIO(imagen))).rotate(180)
    salida = io.BytesIO()
    foto.convert('RGB').save(salida, 'PNG')
    return salida.getvalue()


def unir_por_filas(cajas):
    """[(caja, texto, confianza)] → un texto por fila, con los trozos de izquierda a derecha."""
    filas = []  # [centro_y, alto, [(x, texto)]]
    for caja, texto, *_ in sorted(cajas, key=lambda c: sum(p[1] for p in c[0]) / 4):
        ys = [p[1] for p in caja]
        centro, alto = sum(ys) / 4, max(ys) - min(ys)
        if filas and abs(centro - filas[-1][0]) < filas[-1][1] * 0.6:
            filas[-1][2].append((min(p[0] for p in caja), texto))
        else:
            filas.append([centro, alto, [(min(p[0] for p in caja), texto)]])
    return [''.join(t for _, t in sorted(fila[2])) for fila in filas]


class LectorDni:
    def leer_textos(self, imagen):
        """Devuelve las líneas de texto que se leen en la imagen (bytes)."""
        raise NotImplementedError

    def variantes(self, imagen):
        """Versiones del reverso que se intentan leer, en orden: [(nombre, bytes)].

        Es perezoso: cada versión se prepara solo si la anterior no se pudo leer. 'girada' es la
        foto al revés, que solo vale la pena si en las otras no se encontró la MRZ.
        """
        yield 'original', imagen

    def recortar_titular(self, imagen):
        """Devuelve la foto del titular en JPG (bytes), o None si no se pudo."""
        raise NotImplementedError


class LectorEasyOcr(LectorDni):
    _lector = None

    @classmethod
    def lector(cls):
        # Cargar el modelo tarda, así que se hace una vez y solo si hace falta.
        if cls._lector is None:
            import easyocr
            cls._lector = easyocr.Reader(['es'], gpu=False, verbose=False)
        return cls._lector

    def leer_textos(self, imagen):
        # EasyOCR parte una línea en varios trozos donde hay muchos '<' seguidos: se juntan por fila.
        cajas = self.lector().readtext(imagen, detail=1, allowlist=CARACTERES_MRZ)
        return unir_por_filas(cajas)

    def variantes(self, imagen):
        yield 'original', imagen
        try:
            preparada = preparar_foto(imagen)
            girada = girar_180(imagen)
            girada = preparar_foto(girada) or girada
        except Exception:
            return  # una imagen que PIL no entiende: se queda con el resultado de la original
        if preparada is not None:
            yield 'preparada', preparada
        yield 'girada', girada

    def recortar_titular(self, imagen):
        try:
            from PIL import Image
            foto = Image.open(io.BytesIO(imagen)).convert('RGB')
            ancho, alto = foto.size
            izq, arr, der, aba = ZONA_FOTO
            recorte = foto.crop((int(ancho * izq), int(alto * arr), int(ancho * der), int(alto * aba)))
            salida = io.BytesIO()
            recorte.save(salida, 'JPEG')
            return salida.getvalue()
        except Exception:
            return None


def obtener_lector():
    return LectorEasyOcr()
