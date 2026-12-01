"""Pasos 2 a 8 del contrato: lee la MRZ, la compara con el prestador y con la fuente externa."""
from datetime import date

from .mrz import ErrorMrz, interpretar
from .validadores import NO_DISPONIBLE, nombres_coinciden, obtener_validador


def consultar_fuente(validador, dni):
    """Respuesta de la fuente, o NO_DISPONIBLE si falla o viene mal formada."""
    try:
        datos = validador.consultar(dni)
    except Exception:
        return NO_DISPONIBLE
    if not isinstance(datos, dict) or datos.get('estado') != 'ok':
        return NO_DISPONIBLE
    for campo in ('apellidos', 'nombres'):
        if not isinstance(datos.get(campo), str) or not datos[campo].strip():
            return NO_DISPONIBLE
    return datos


def leer_mrz(lector, reverso):
    """Intenta cada versión del reverso hasta leer una MRZ válida.

    Devuelve (Lectura, None) o (None, motivo). Los dígitos de control deciden: una versión
    nunca se acepta con datos que no los pasen. 'mrz_invalida' (se leyó pero no cuadra) pesa
    más que 'mrz_ilegible' (no se encontró), y si ya se encontró la MRZ no se prueba al revés.
    """
    motivo = None
    for nombre, imagen in lector.variantes(reverso):
        if nombre == 'girada' and motivo == 'mrz_invalida':
            break
        try:
            return interpretar(lector.leer_textos(imagen)), None
        except ErrorMrz as error:
            if motivo != 'mrz_invalida':
                motivo = error.motivo
    return None, motivo or 'mrz_ilegible'  # sin ninguna versión que leer, tampoco se valida


def analizar(anverso, reverso, prestador, lector):
    """Devuelve (lectura o None, foto del titular o None, motivos, fuente).

    fuente es {"nombre": ..., "estado": coincide | no_coincide | no_disponible}.
    """
    motivos = []
    lectura = None
    fuente = {'nombre': '', 'estado': 'no_disponible'}
    try:
        lectura, motivo = leer_mrz(lector, reverso)
        if motivo:
            motivos.append(motivo)
    except Exception:
        # El OCR no está instalado o falló: no es culpa del prestador, lo revisa un administrador.
        motivos.append('lector_no_disponible')

    if lectura:
        if lectura.dni != prestador.dni:
            motivos.append('dni_distinto')
        if lectura.fecha_vencimiento < date.today():
            motivos.append('dni_vencido')

    try:
        foto = lector.recortar_titular(anverso)
    except Exception:
        foto = None
    if foto is None:
        motivos.append('sin_foto')

    # Solo se consulta si hay un DNI válido y es el del prestador: si no, ya va a revisión.
    if lectura and 'dni_distinto' not in motivos:
        validador = obtener_validador()
        datos = consultar_fuente(validador, lectura.dni)
        fuente['nombre'] = validador.nombre
        if datos['estado'] != 'ok':
            motivos.append('fuente_no_disponible')
        elif nombres_coinciden(lectura, datos):
            fuente['estado'] = 'coincide'
        else:
            fuente['estado'] = 'no_coincide'
            motivos.append('nombres_distintos')

    return lectura, foto, motivos, fuente


def hay_revision_manual(motivos):
    """Todo motivo salvo el informativo 'sin_foto' manda el caso a revisión."""
    return any(m != 'sin_foto' for m in motivos)
