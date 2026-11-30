package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.R
import pe.tecsup.chambape.data.auth.AuthRepository
import pe.tecsup.chambape.domain.model.ErrorAuth
import pe.tecsup.chambape.domain.model.TipoErrorAuth

data class AuthUiState(
    val nombre: String = "",
    val correo: String = "",
    val clave: String = "",
    val camposVacios: Boolean = false,
    val claveCorta: Boolean = false,
    val cargando: Boolean = false,
    val error: TipoErrorAuth? = null,
    /** Registro de cliente por pasos: 0 nombre, 1 correo, 2 contraseña. */
    val paso: Int = 0,
    /** Error del campo del paso actual (recurso de texto), debajo del campo. */
    val errorNombre: Int? = null,
    val errorCorreo: Int? = null,
    val errorClave: Int? = null,
)

class AuthViewModel(private val auth: AuthRepository) : ViewModel() {
    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    fun cambiarNombre(v: String) = _uiState.update { it.copy(nombre = v.take(NOMBRE_MAXIMO), camposVacios = false, errorNombre = null) }
    fun cambiarCorreo(v: String) = _uiState.update { it.copy(correo = v.trim(), camposVacios = false, error = null, errorCorreo = null) }
    fun cambiarClave(v: String) =
        _uiState.update { it.copy(clave = v, camposVacios = false, claveCorta = false, error = null, errorClave = null) }

    /** Registro de cliente: valida el paso actual y avanza; en el último crea la cuenta. */
    fun siguienteRegistro() {
        val s = _uiState.value
        if (s.cargando) return
        val error = when (s.paso) {
            PASO_NOMBRE -> R.string.error_nombre.takeIf { s.nombre.trim().length < 2 }
            PASO_CORREO -> errorDeCorreo(s.correo)
            else -> R.string.error_clave_minima.takeIf { s.clave.length < CLAVE_MINIMA }
        }
        when {
            error != null -> _uiState.update {
                when (s.paso) {
                    PASO_NOMBRE -> it.copy(errorNombre = error)
                    PASO_CORREO -> it.copy(errorCorreo = error)
                    else -> it.copy(errorClave = error)
                }
            }
            s.paso < PASO_CLAVE -> _uiState.update { it.copy(paso = it.paso + 1, error = null) }
            else -> registrar()
        }
    }

    /** Retrocede un paso sin perder lo escrito; false si ya está en el primero. */
    fun atrasRegistro(): Boolean {
        val s = _uiState.value
        if (s.cargando || s.paso == 0) return false
        _uiState.update { it.copy(paso = it.paso - 1, error = null) }
        return true
    }

    fun ingresar() {
        val s = _uiState.value
        if (s.correo.isBlank() || s.clave.isBlank()) {
            _uiState.update { it.copy(camposVacios = true) }
            return
        }
        ejecutar { auth.ingresar(s.correo, s.clave) }
    }

    fun registrar() {
        val s = _uiState.value
        if (s.nombre.isBlank() || s.correo.isBlank() || s.clave.isBlank()) {
            _uiState.update { it.copy(camposVacios = true) }
            return
        }
        if (s.clave.length < CLAVE_MINIMA) {
            _uiState.update { it.copy(claveCorta = true) }
            return
        }
        ejecutar { auth.registrarCliente(s.nombre.trim(), s.correo, s.clave) }
    }

    private fun ejecutar(accion: suspend () -> Unit) {
        if (_uiState.value.cargando) return
        _uiState.update { it.copy(cargando = true, error = null) }
        viewModelScope.launch {
            val error = try {
                accion()
                null
            } catch (e: ErrorAuth) {
                e.tipo
            }
            _uiState.update {
                // Un error de un campo lleva al paso donde se corrige y se muestra debajo del campo.
                when (error) {
                    TipoErrorAuth.CORREO_EN_USO -> it.copy(cargando = false, paso = PASO_CORREO, errorCorreo = R.string.error_correo_en_uso)
                    TipoErrorAuth.CORREO_INVALIDO -> it.copy(cargando = false, paso = PASO_CORREO, errorCorreo = R.string.error_correo_invalido)
                    TipoErrorAuth.CLAVE_DEBIL -> it.copy(cargando = false, paso = PASO_CLAVE, errorClave = R.string.error_clave_debil)
                    else -> it.copy(cargando = false, error = error)
                }
            }
        }
    }

    companion object {
        const val CLAVE_MINIMA = 6
        const val NOMBRE_MAXIMO = 60
        const val PASO_NOMBRE = 0
        const val PASO_CORREO = 1
        const val PASO_CLAVE = 2
        private val CORREO = Regex("""^[^@\s]+@[^@\s]+\.[^@\s]+$""")

        fun errorDeCorreo(correo: String): Int? = when {
            correo.isBlank() -> R.string.error_obligatorio
            !CORREO.matches(correo.trim()) -> R.string.error_correo_formato
            else -> null
        }
    }
}
