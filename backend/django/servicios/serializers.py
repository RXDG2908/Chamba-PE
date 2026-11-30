from math import isfinite
import re

from rest_framework import serializers

from prestadores.models import Prestador, Rubro
from prestadores.serializers import RubroSerializer
from usuarios.validadores import nombre_de_persona

from .codigo_seguimiento import codigo_de
from .distancias import distancia_km
from .models import CambioEstado, Solicitud


class CoordenadaField(serializers.FloatField):
    def __init__(self, limite, **kwargs):
        self.limite = limite
        super().__init__(error_messages={
            'required': 'Este parámetro es obligatorio.',
            'invalid': 'Ingresa una coordenada numérica válida.',
            'null': 'Este parámetro es obligatorio.',
        }, **kwargs)

    def to_internal_value(self, data):
        valor = super().to_internal_value(data)
        if not isfinite(valor):
            raise serializers.ValidationError('Ingresa una coordenada numérica finita.')
        if not -self.limite <= valor <= self.limite:
            raise serializers.ValidationError(
                f'La coordenada debe estar entre {-self.limite} y {self.limite} grados.'
            )
        return valor


class BusquedaPrestadorSerializer(serializers.Serializer):
    rubro = serializers.IntegerField(min_value=1, error_messages={
        'required': 'El parámetro rubro es obligatorio.',
        'invalid': 'El rubro debe ser un ID entero válido.',
        'min_value': 'El rubro debe ser un ID entero positivo.',
        'null': 'El parámetro rubro es obligatorio.',
        'max_string_length': 'El ID del rubro es demasiado largo.',
    })
    latitud = CoordenadaField(limite=90)
    longitud = CoordenadaField(limite=180)

    def validate_rubro(self, value):
        # Evita desbordamientos al consultar IDs demasiado grandes en SQLite.
        if value > 9223372036854775807 or not Rubro.objects.filter(pk=value).exists():
            raise serializers.ValidationError('No existe un rubro con ese ID.')
        return value


class PrestadorBusquedaSerializer(serializers.ModelSerializer):
    rubros = RubroSerializer(many=True, read_only=True)
    # Coordenadas numéricas del centro de cobertura, listas para el mapa.
    latitud = serializers.FloatField(read_only=True)
    longitud = serializers.FloatField(read_only=True)
    distancia_km = serializers.FloatField(read_only=True)
    # HU-12: null mientras no tenga calificaciones.
    calificacion_promedio = serializers.FloatField(read_only=True, allow_null=True)
    # Perfil: nombre de la empresa o de la persona, y la ruta de su foto (o null).
    nombre_publico = serializers.CharField(read_only=True)
    foto = serializers.SerializerMethodField()
    # Insignia «Nuevo»: registrado hace menos de DIAS_NUEVO días.
    nuevo = serializers.BooleanField(source='es_nuevo', read_only=True)

    class Meta:
        model = Prestador
        fields = [
            'id', 'nombres', 'apellidos', 'rubros', 'latitud', 'longitud', 'distancia_km',
            'calificacion_promedio', 'calificaciones_total', 'tipo', 'nombre_publico', 'descripcion', 'foto', 'nuevo',
        ]

    def get_foto(self, prestador):
        perfil = getattr(prestador.usuario, 'perfil', None)
        return perfil.foto.url if perfil and perfil.foto else None

    def to_representation(self, instance):
        datos = super().to_representation(instance)
        # Solo la salida pública: los cálculos usan las coordenadas originales.
        for campo in ('latitud', 'longitud'):
            datos[campo] = round(datos[campo], 3)
        return datos


class SolicitudSerializer(serializers.ModelSerializer):
    """Envío de una solicitud por el cliente (HU-4)."""

    class Meta:
        model = Solicitud
        fields = [
            'id', 'prestador', 'rubro', 'cliente_nombre', 'cliente_telefono',
            'descripcion', 'latitud', 'longitud', 'estado', 'creada', 'codigo_seguimiento',
        ]
        read_only_fields = ['id', 'estado', 'creada']

    # HU-11: solo se entrega a quien crea la solicitud; con él sigue el estado sin cuenta.
    codigo_seguimiento = serializers.SerializerMethodField()

    def get_codigo_seguimiento(self, solicitud):
        return codigo_de(solicitud.pk)

    cliente_nombre = serializers.CharField(max_length=100, trim_whitespace=False, error_messages={
        'blank': 'Ingresa un nombre con al menos una letra.',
    })
    cliente_telefono = serializers.CharField(trim_whitespace=False, error_messages={
        'blank': 'Ingresa exactamente 9 d\u00edgitos del 0 al 9, sin +51 ni espacios.',
    })
    descripcion = serializers.CharField(max_length=500, trim_whitespace=False, error_messages={
        'blank': 'Describe el trabajo; no lo dejes en blanco.',
    })

    def validate_cliente_telefono(self, valor):
        if not re.fullmatch(r'[0-9]{9}', valor):
            raise serializers.ValidationError('Ingresa exactamente 9 dígitos del 0 al 9, sin +51 ni espacios.')
        return valor

    def validate_cliente_nombre(self, valor):
        return nombre_de_persona(valor)

    def validate_descripcion(self, valor):
        if not valor.strip():
            raise serializers.ValidationError('Describe el trabajo; no uses solo espacios.')
        return valor

    def validate(self, datos):
        prestador = datos['prestador']
        # HU-9: solo un prestador verificado por administración recibe solicitudes.
        if prestador.estado != Prestador.Estado.VERIFICADO:
            raise serializers.ValidationError({'prestador': 'El prestador aún no está verificado.'})
        # HU-13: un prestador suspendido o bloqueado tampoco recibe solicitudes.
        from administracion.models import sancion_vigente
        if not prestador.disponible or sancion_vigente(prestador.usuario_id) is not None:
            raise serializers.ValidationError({'prestador': 'El prestador no está disponible.'})
        if not prestador.rubros.filter(pk=datos['rubro'].pk).exists():
            raise serializers.ValidationError({'rubro': 'El prestador no ofrece ese rubro.'})
        distancia = distancia_km(
            prestador.latitud, prestador.longitud, datos['latitud'], datos['longitud'],
        )
        # Mismo límite inclusivo que la búsqueda (HU-3).
        if distancia > prestador.radio_cobertura_km + 1e-9:
            raise serializers.ValidationError(
                {'prestador': 'Tu ubicación está fuera del área de cobertura del prestador.'}
            )
        return datos


class CambioEstadoSerializer(serializers.ModelSerializer):
    """Una etapa del historial (HU-11)."""
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)

    class Meta:
        model = CambioEstado
        fields = ['estado', 'estado_display', 'fecha']


class EstadoSolicitudSerializer(serializers.ModelSerializer):
    """Lo que ve el cliente al consultar su solicitud; sin datos de contacto."""
    prestador_nombres = serializers.CharField(source='prestador.nombres', read_only=True)
    prestador_apellidos = serializers.CharField(source='prestador.apellidos', read_only=True)
    rubro = serializers.StringRelatedField()
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    historial = CambioEstadoSerializer(many=True, read_only=True)

    class Meta:
        model = Solicitud
        fields = [
            'id', 'prestador', 'prestador_nombres', 'prestador_apellidos', 'rubro',
            'estado', 'estado_display', 'creada', 'respondida', 'historial',
        ]


class SolicitudRecibidaSerializer(serializers.ModelSerializer):
    """Lo que ve el prestador: incluye el contacto del cliente para atenderlo."""
    rubro = serializers.StringRelatedField()
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    # HU-11: a qué estado puede pasarla ahora el prestador (null si no puede avanzarla).
    siguiente_estado = serializers.CharField(read_only=True, allow_null=True)
    historial = CambioEstadoSerializer(many=True, read_only=True)
    # Si la rechazó, el prestador ya no necesita llamar al cliente: su teléfono deja de mostrarse.
    cliente_telefono = serializers.SerializerMethodField()

    def get_cliente_telefono(self, solicitud):
        return None if solicitud.estado == Solicitud.Estado.RECHAZADA else solicitud.cliente_telefono

    class Meta:
        model = Solicitud
        fields = [
            'id', 'rubro', 'cliente_nombre', 'cliente_telefono', 'descripcion',
            'latitud', 'longitud', 'estado', 'estado_display', 'siguiente_estado', 'historial',
            'creada', 'respondida',
        ]
