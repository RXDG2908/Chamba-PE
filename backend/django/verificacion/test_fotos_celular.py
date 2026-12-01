"""
Impedimento 24: fotos del DNI tomadas con el celular (inclinadas, chicas, oscuras o al revés).

1. La preparación de la foto (enderezar, ampliar, contraste) con imágenes dibujadas: no
   necesita EasyOCR.
2. Los reintentos con varias versiones del reverso, con un lector falso.
3. La reparación del relleno de la MRZ y los nombres sin el '<' del medio.
4. Con EasyOCR real (si sus modelos están en la PC): la muestra ficticia válida, degradada como
   la saca un celular, ahora se lee bien.

Todos los datos son ficticios.
"""
import io
from unittest import skipUnless

from django.test import SimpleTestCase
from PIL import Image, ImageDraw, ImageEnhance

from .lector import LectorDni, angulo_inclinacion, preparar_foto
from .models import IntentoDni
from .mrz import ErrorMrz, campo_total, digito_control, interpretar
from .servicio import leer_mrz
from .test_muestras_dni import MUESTRAS, OCR_LISTO, BaseMuestras
from .tests import hacer_mrz
from .validadores import nombres_coinciden


def tarjeta(ancho=1800, alto=900, fondo=235, tinta=20):
    """Una «tarjeta» con 3 franjas de texto, como la MRZ, en escala de grises."""
    foto = Image.new('L', (ancho, alto), fondo)
    dibujo = ImageDraw.Draw(foto)
    for fila in range(3):
        y = int(alto * (0.55 + fila * 0.12))
        for x in range(int(ancho * 0.05), int(ancho * 0.95), max(ancho // 60, 4)):
            dibujo.rectangle((x, y, x + max(ancho // 90, 2), y + alto // 18), fill=tinta)
    return foto


def a_bytes(foto, formato='JPEG'):
    salida = io.BytesIO()
    foto.save(salida, formato)
    return salida.getvalue()


class PrepararFotoTests(SimpleTestCase):
    def test_una_foto_recta_grande_y_con_luz_no_se_toca(self):
        self.assertIsNone(preparar_foto(a_bytes(tarjeta())))

    def test_mide_la_inclinacion_hacia_los_dos_lados(self):
        for grados in (3, -5, 8, -12):
            with self.subTest(grados=grados):
                girada = tarjeta().rotate(grados, expand=True, fillcolor=235)
                # Para enderezarla hay que girarla lo mismo en sentido contrario (medio grado de margen).
                self.assertAlmostEqual(angulo_inclinacion(girada), -grados, delta=0.5)

    def test_endereza_la_foto_inclinada(self):
        preparada = preparar_foto(a_bytes(tarjeta().rotate(4, expand=True, fillcolor=235)))
        self.assertIsNotNone(preparada)
        self.assertAlmostEqual(angulo_inclinacion(Image.open(io.BytesIO(preparada))), 0, delta=0.5)

    def test_amplia_la_foto_chica(self):
        preparada = Image.open(io.BytesIO(preparar_foto(a_bytes(tarjeta(600, 300)))))
        self.assertEqual(preparada.width, 1800)
        self.assertEqual(preparada.height, 900)

    def test_sube_el_contraste_de_la_foto_oscura(self):
        oscura = a_bytes(tarjeta(fondo=90, tinta=10))
        preparada = Image.open(io.BytesIO(preparar_foto(oscura)))
        minimo, maximo = preparada.getextrema()
        self.assertGreaterEqual(maximo - minimo, 240)


class LectorPorVersiones(LectorDni):
    """Lector falso: cada versión del reverso devuelve lo que diga el diccionario."""

    def __init__(self, respuestas):
        self.respuestas = respuestas
        self.leidas = []

    def variantes(self, imagen):
        for nombre in self.respuestas:
            yield nombre, nombre.encode()

    def leer_textos(self, imagen):
        nombre = imagen.decode()
        self.leidas.append(nombre)
        return self.respuestas[nombre]


ILEGIBLE = ['NADA QUE LEER']
def mrz_invalida():
    """La MRZ completa, pero con el dígito de control del nacimiento mal leído."""
    l1, l2, l3 = hacer_mrz()
    return [l1, l2[:6] + str((int(l2[6]) + 1) % 10) + l2[7:], l3]


INVALIDA = mrz_invalida()


class LeerMrzTests(SimpleTestCase):
    def test_si_la_original_se_lee_no_se_prueba_otra(self):
        lector = LectorPorVersiones({'original': hacer_mrz(), 'preparada': hacer_mrz(dni='87654321')})
        lectura, motivo = leer_mrz(lector, b'reverso')
        self.assertEqual((lectura.dni, motivo, lector.leidas), ('12345678', None, ['original']))

    def test_si_la_original_falla_se_lee_la_preparada(self):
        lector = LectorPorVersiones({'original': ILEGIBLE, 'preparada': hacer_mrz()})
        lectura, motivo = leer_mrz(lector, b'reverso')
        self.assertEqual((lectura.dni, motivo), ('12345678', None))

    def test_la_foto_al_reves_se_lee_girada(self):
        lector = LectorPorVersiones({'original': ILEGIBLE, 'preparada': ILEGIBLE, 'girada': hacer_mrz()})
        lectura, motivo = leer_mrz(lector, b'reverso')
        self.assertEqual((lectura.dni, motivo), ('12345678', None))

    def test_si_ya_se_encontro_la_mrz_no_se_prueba_al_reves(self):
        lector = LectorPorVersiones({'original': INVALIDA, 'preparada': ILEGIBLE, 'girada': hacer_mrz()})
        lectura, motivo = leer_mrz(lector, b'reverso')
        self.assertEqual((lectura, motivo, lector.leidas), (None, 'mrz_invalida', ['original', 'preparada']))

    def test_si_ninguna_se_lee_queda_el_motivo_mas_claro(self):
        lector = LectorPorVersiones({'original': ILEGIBLE, 'preparada': INVALIDA})
        self.assertEqual(leer_mrz(lector, b'reverso'), (None, 'mrz_invalida'))
        self.assertEqual(leer_mrz(LectorPorVersiones({'original': ILEGIBLE}), b'reverso'), (None, 'mrz_ilegible'))

    def test_el_lector_base_solo_prueba_la_original(self):
        self.assertEqual(list(LectorDni().variantes(b'x')), [('original', b'x')])


class RellenoYNombresTests(SimpleTestCase):
    def test_un_menor_que_leido_como_otro_caracter_en_el_relleno_se_repone(self):
        l1, l2, l3 = hacer_mrz()
        for linea in (0, 1):
            with self.subTest(linea=linea + 1):
                lineas = [l1, l2, l3]
                pos = 20 if linea == 0 else 22  # datos opcionales de cada línea
                lineas[linea] = lineas[linea][:pos] + '2' + lineas[linea][pos + 1:]
                self.assertEqual(interpretar(lineas).dni, '12345678')

    def test_un_numero_de_dni_mal_leido_no_se_repara(self):
        l1, l2, l3 = hacer_mrz()
        with self.assertRaises(ErrorMrz):
            interpretar([l1[:7] + '9' + l1[8:], l2, l3])

    def test_el_relleno_no_se_toca_si_ya_cuadra(self):
        # Una 'X' de verdad en los datos opcionales, con el dígito total que le corresponde: si
        # se «reparara» a '<', el dígito total dejaría de cuadrar.
        l1, l2, l3 = hacer_mrz()
        cuerpo = l2[:22] + 'X' + l2[23:29]
        l2 = cuerpo + str(digito_control(campo_total(l1, cuerpo + '0')))
        self.assertEqual(interpretar([l1, l2, l3]).dni, '12345678')

    def test_nombres_sin_el_menor_que_del_medio_coinciden(self):
        lectura = interpretar(hacer_mrz(nombres='JUANCARLOS'))
        self.assertTrue(nombres_coinciden(lectura, {'apellidos': 'Pérez Gómez', 'nombres': 'Juan Carlos'}))

    def test_sin_espacios_las_letras_y_el_orden_siguen_mandando(self):
        lectura = interpretar(hacer_mrz(nombres='JUANCARLOS'))
        for nombres in ('Carlos Juan', 'Juan Carlo', 'Juan Carlos Alberto'):
            with self.subTest(nombres=nombres):
                self.assertFalse(nombres_coinciden(lectura, {'apellidos': 'Pérez Gómez', 'nombres': nombres}))


@skipUnless(OCR_LISTO, 'EasyOCR o sus modelos no están en esta PC (ver docs/pruebas-T19.4.md).')
class FotosDeCelularConOcrRealTests(BaseMuestras):
    """La muestra válida degradada como la saca un celular: antes del 30/11 iban a revisión manual."""

    def test_fotos_de_celular_se_leen_y_validan(self):
        anverso = (MUESTRAS / '1-valido-anverso.jpg').read_bytes()
        original = Image.open(MUESTRAS / '1-valido-reverso.jpg').convert('RGB')
        ancho, alto = original.size
        variantes = {
            'inclinada 3 grados': original.rotate(3, expand=True, fillcolor='white'),
            'inclinada -5 grados': original.rotate(-5, expand=True, fillcolor='white'),
            'inclinada 8 grados': original.rotate(8, expand=True, fillcolor='white'),
            'mitad de tamaño': original.resize((ancho // 2, alto // 2)),
            'un tercio': original.resize((ancho // 3, alto // 3)),
            'oscura': ImageEnhance.Brightness(original).enhance(0.4),
            'al revés': original.rotate(180),
        }
        for nombre, foto in variantes.items():
            with self.subTest(nombre):
                IntentoDni.objects.all().delete()  # máximo 5 intentos por día
                cuerpo = self.enviar(anverso, a_bytes(foto))
                self.assertEqual((cuerpo['resultado'], cuerpo['motivos']), ('validado', []))
                self.assertEqual((cuerpo['lectura']['dni'], cuerpo['lectura']['apellidos']),
                                 ('12345678', 'PEREZ GOMEZ'))
