package pe.tecsup.chambape.ui.viewmodel

import androidx.annotation.StringRes
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.R
import pe.tecsup.chambape.data.auth.AuthRepository
import pe.tecsup.chambape.data.repository.PrestadorRepository
import pe.tecsup.chambape.data.repository.RegistroPrestadorRepository
import pe.tecsup.chambape.device.Coordenadas
import pe.tecsup.chambape.domain.model.DatosRegistroPrestador
import pe.tecsup.chambape.domain.model.ErrorAuth
import pe.tecsup.chambape.domain.model.ErrorDatos
import pe.tecsup.chambape.domain.model.ErrorRegistro
import pe.tecsup.chambape.domain.model.Rubro
import pe.tecsup.chambape.domain.model.TipoError
import pe.tecsup.chambape.domain.model.TipoErrorAuth

/** Mensaje de error de un campo: validado en la app (recurso) o devuelto por el servidor (texto). */
sealed interface MensajeCampo {
    data class Recurso(@StringRes val id: Int) : MensajeCampo
    data class Texto(val texto: String) : MensajeCampo
}

/** Nombres de campo: los mismos que usa la API, para colocar sus errores en el sitio correcto. */
object Campo {
    const val CORREO = "email"
    const val CLAVE = "password"
    const val NOMBRES = "nombres"
    const val APELLIDOS = "apellidos"
    const val DNI = "dni"
    const val TELEFONO = "telefono"
    const val RUBROS = "rubros"
    const val UBICACION = "latitud"
    const val LONGITUD = "longitud"
    const val RADIO = "radio_cobertura_km"
    const val GENERAL = "detail"
}

data class RegistroPrestadorUiState(
    val correo: String = "",
    val clave: String = "",
    val nombres: String = "",
    val apellidos: String = "",
    val dni: String = "",
    val telefono: String = "",
    val rubrosDisponibles: List<Rubro>? = null,
    val errorRubros: TipoError? = null,
    val rubros: Set<Int> = emptySet(),
    val ubicacion: Coordenadas? = null,
    val radioKm: Int = 5,
    val errores: Map<String, MensajeCampo> = emptyMap(),
    val enviando: Boolean = false,
    val errorGeneral: MensajeCampo? = null,
    /** Paso del asistente que se ve (ver [RegistroPrestadorViewModel.PASOS]). */
    val paso: Int = 0,
)

class RegistroPrestadorViewModel(
    private val auth: AuthRepository,
    private val registro: RegistroPrestadorRepository,
    private val prestadores: PrestadorRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(RegistroPrestadorUiState())
    val uiState: StateFlow<RegistroPrestadorUiState> = _uiState.asStateFlow()

    init {
        cargarRubros()
    }

    fun cargarRubros() {
        _uiState.update { it.copy(errorRubros = null) }
        viewModelScope.launch {
            _uiState.update {
                try {
                    it.copy(rubrosDisponibles = prestadores.rubros().valor)
                } catch (e: ErrorDatos) {
                    it.copy(errorRubros = e.tipo)
                }
            }
        }
    }

    fun cambiar(campo: String, valor: String) = _uiState.update {
        when (campo) {
            Campo.CORREO -> it.copy(correo = valor)
            Campo.CLAVE -> it.copy(clave = valor)
            Campo.NOMBRES -> it.copy(nombres = valor)
            Campo.APELLIDOS -> it.copy(apellidos = valor)
            Campo.DNI -> it.copy(dni = valor.filter(Char::isDigit).take(8))
            Campo.TELEFONO -> it.copy(telefono = valor.filter(Char::isDigit).take(TELEFONO_DIGITOS))
            else -> it
        }.copy(errores = it.errores - campo, errorGeneral = null)
    }

    fun alternarRubro(id: Int) = _uiState.update {
        it.copy(rubros = if (id in it.rubros) it.rubros - id else it.rubros + id, errores = it.errores - Campo.RUBROS)
    }

    fun elegirUbicacion(latitud: Double, longitud: Double) = _uiState.update {
        it.copy(
            ubicacion = Coordenadas(latitud, longitud),
            errores = it.errores - Campo.UBICACION - Campo.LONGITUD,
        )
    }

    fun cambiarRadio(km: Int) = _uiState.update { it.copy(radioKm = km.coerceIn(RADIO_MINIMO, RADIO_MAXIMO)) }

    /** Valida solo el paso actual y avanza; en el último, envía el registro. */
    fun siguiente() {
        val s = _uiState.value
        if (s.enviando) return
        if (s.paso >= PASO_REVISAR) return registrar()
        val errores = validar(s).filterKeys { pasoDe(it) == s.paso }
        _uiState.update {
            if (errores.isEmpty()) it.copy(paso = it.paso + 1, errores = emptyMap(), errorGeneral = null)
            else it.copy(errores = errores)
        }
    }

    /** Retrocede un paso sin perder lo escrito; devuelve false si ya está en el primero. */
    fun atras(): Boolean {
        val s = _uiState.value
        if (s.enviando || s.paso == 0) return false
        _uiState.update { it.copy(paso = it.paso - 1, errorGeneral = null) }
        return true
    }

    /** Desde la revisión, vuelve al paso que se quiere corregir. */
    fun irAPaso(paso: Int) = _uiState.update {
        if (it.enviando) it else it.copy(paso = paso.coerceIn(0, PASO_REVISAR), errorGeneral = null)
    }

    fun registrar() {
        val s = _uiState.value
        if (s.enviando) return
        val errores = validar(s)
        val ubicacion = s.ubicacion
        if (errores.isNotEmpty() || ubicacion == null) {
            // Con datos inválidos no se crea ninguna cuenta: se vuelve al primer paso con errores.
            _uiState.update { it.copy(errores = errores, errorGeneral = REVISA_CAMPOS, paso = primerPaso(errores, it.paso)) }
            return
        }
        val datos = DatosRegistroPrestador(
            nombres = s.nombres, apellidos = s.apellidos, dni = s.dni, telefono = s.telefono,
            rubros = s.rubros, latitud = ubicacion.latitud, longitud = ubicacion.longitud, radioKm = s.radioKm,
        )
        _uiState.update { it.copy(enviando = true, errores = emptyMap(), errorGeneral = null) }
        viewModelScope.launch {
            var errores2: Map<String, MensajeCampo> = emptyMap()
            var general: MensajeCampo? = null
            try {
                auth.registrarPrestador("${s.nombres.trim()} ${s.apellidos.trim()}", s.correo, s.clave) { token ->
                    registro.registrar(token, datos)
                }
            } catch (e: ErrorRegistro) {
                // "detail" no pertenece a ningún campo: se muestra como error general.
                errores2 = e.campos.filterKeys { it != Campo.GENERAL }.mapValues { MensajeCampo.Texto(it.value) }
                general = e.campos[Campo.GENERAL]?.let { MensajeCampo.Texto(it) } ?: REVISA_CAMPOS
            } catch (e: ErrorDatos) {
                general = MensajeCampo.Recurso(recursoDe(e.tipo))
            } catch (e: ErrorAuth) {
                when (e.tipo) {
                    TipoErrorAuth.CORREO_EN_USO -> errores2 = mapOf(Campo.CORREO to MensajeCampo.Recurso(R.string.error_correo_en_uso))
                    TipoErrorAuth.CORREO_INVALIDO -> errores2 = mapOf(Campo.CORREO to MensajeCampo.Recurso(R.string.error_correo_invalido))
                    TipoErrorAuth.CLAVE_DEBIL -> errores2 = mapOf(Campo.CLAVE to MensajeCampo.Recurso(R.string.error_clave_debil))
                    TipoErrorAuth.SIN_CONEXION -> general = MensajeCampo.Recurso(R.string.error_sin_conexion)
                    else -> general = MensajeCampo.Recurso(R.string.error_desconocido)
                }
                if (errores2.isNotEmpty()) general = REVISA_CAMPOS
            }
            _uiState.update {
                it.copy(enviando = false, errores = errores2, errorGeneral = general, paso = primerPaso(errores2, it.paso))
            }
        }
    }

    private fun validar(s: RegistroPrestadorUiState): Map<String, MensajeCampo> = buildMap {
        fun error(campo: String, @StringRes id: Int) = put(campo, MensajeCampo.Recurso(id))
        AuthViewModel.errorDeCorreo(s.correo)?.let { error(Campo.CORREO, it) }
        if (s.clave.length < AuthViewModel.CLAVE_MINIMA) error(Campo.CLAVE, R.string.error_clave_minima)
        if (s.nombres.isBlank()) error(Campo.NOMBRES, R.string.error_obligatorio)
        if (s.apellidos.isBlank()) error(Campo.APELLIDOS, R.string.error_obligatorio)
        if (s.dni.length != 8) error(Campo.DNI, R.string.error_dni)
        if (s.telefono.isNotEmpty() && s.telefono.length != TELEFONO_DIGITOS) error(Campo.TELEFONO, R.string.error_telefono)
        if (s.rubros.isEmpty()) error(Campo.RUBROS, R.string.error_rubros)
        if (s.ubicacion == null) error(Campo.UBICACION, R.string.error_ubicacion_cobertura)
    }

    private fun recursoDe(tipo: TipoError) = when (tipo) {
        TipoError.SIN_CONEXION -> R.string.error_sin_conexion
        TipoError.SERVIDOR -> R.string.error_servidor
        TipoError.DATOS_INVALIDOS -> R.string.error_datos_invalidos
        TipoError.CUENTA_NO_VINCULADA -> R.string.error_cuenta_no_vinculada
    }

    companion object {
        const val PASO_CUENTA = 0
        const val PASO_DATOS = 1
        const val PASO_RUBROS = 2
        const val PASO_COBERTURA = 3
        const val PASO_REVISAR = 4
        const val TELEFONO_DIGITOS = 9

        /** En qué paso se corrige cada campo (también los que devuelve el servidor). */
        fun pasoDe(campo: String): Int = when (campo) {
            Campo.CORREO, Campo.CLAVE -> PASO_CUENTA
            Campo.NOMBRES, Campo.APELLIDOS, Campo.DNI, Campo.TELEFONO -> PASO_DATOS
            Campo.RUBROS -> PASO_RUBROS
            Campo.UBICACION, Campo.LONGITUD, Campo.RADIO -> PASO_COBERTURA
            else -> PASO_REVISAR
        }

        private fun primerPaso(errores: Map<String, MensajeCampo>, actual: Int) =
            errores.keys.minOfOrNull(::pasoDe) ?: actual

        const val RADIO_MINIMO = 1
        const val RADIO_MAXIMO = 50
        private val REVISA_CAMPOS = MensajeCampo.Recurso(R.string.registro_revisa_campos)
    }
}
