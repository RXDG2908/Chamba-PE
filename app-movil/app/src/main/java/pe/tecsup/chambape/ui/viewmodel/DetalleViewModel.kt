package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.data.repository.ContextoBusqueda
import pe.tecsup.chambape.data.repository.PrestadorRepository
import pe.tecsup.chambape.data.repository.SolicitudRepository
import pe.tecsup.chambape.device.Notificador
import pe.tecsup.chambape.domain.model.NuevaSolicitud
import pe.tecsup.chambape.domain.model.Prestador
import pe.tecsup.chambape.domain.model.Sesion

data class DetalleUiState(
    val cargando: Boolean = true,
    val prestador: Prestador? = null,
    val descripcion: String = "",
    val telefono: String = "",
    val descripcionCorta: Boolean = false,
    val telefonoInvalido: Boolean = false,
    /** Sin una búsqueda previa no hay rubro ni ubicación para enviar la solicitud. */
    val sinBusqueda: Boolean = false,
    /** Dónde se pide el servicio (la dirección de la última búsqueda); null si no hubo búsqueda. */
    val lugar: String? = null,
    val enviando: Boolean = false,
    val enviada: Boolean = false,
    val errorEnvio: Boolean = false,
)

class DetalleViewModel(
    private val prestadorId: Int,
    private val sesion: Sesion,
    private val prestadores: PrestadorRepository,
    private val solicitudes: SolicitudRepository,
    private val notificador: Notificador,
    private val contexto: ContextoBusqueda,
) : ViewModel() {
    private val _uiState = MutableStateFlow(DetalleUiState(lugar = contexto.ultima?.direccion))
    val uiState: StateFlow<DetalleUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            val prestador = prestadores.prestador(prestadorId)
            _uiState.update { it.copy(cargando = false, prestador = prestador) }
        }
    }

    fun cambiarDescripcion(v: String) =
        _uiState.update { it.copy(descripcion = v.take(DESCRIPCION_MAXIMA), descripcionCorta = false, errorEnvio = false) }

    fun cambiarTelefono(v: String) = _uiState.update {
        it.copy(telefono = v.filter(Char::isDigit).take(TELEFONO_DIGITOS), telefonoInvalido = false, errorEnvio = false)
    }

    fun alternarFavorito() {
        viewModelScope.launch {
            val favorito = prestadores.alternarFavorito(prestadorId)
            _uiState.update { it.copy(prestador = it.prestador?.copy(favorito = favorito)) }
        }
    }

    fun enviar() {
        val s = _uiState.value
        val prestador = s.prestador ?: return
        if (s.enviando || s.enviada) return // evita el doble envío
        val descripcionCorta = s.descripcion.trim().length < DESCRIPCION_MINIMA
        val telefonoInvalido = s.telefono.length != TELEFONO_DIGITOS
        val busqueda = contexto.ultima
        if (descripcionCorta || telefonoInvalido || busqueda == null) {
            _uiState.update {
                it.copy(descripcionCorta = descripcionCorta, telefonoInvalido = telefonoInvalido, sinBusqueda = busqueda == null)
            }
            return
        }
        _uiState.update { it.copy(enviando = true, errorEnvio = false) }
        viewModelScope.launch {
            val ok = try {
                solicitudes.crear(
                    sesion, prestador,
                    NuevaSolicitud(busqueda.rubroId, s.descripcion, s.telefono, busqueda.latitud, busqueda.longitud),
                )
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                false
            }
            if (ok) notificador.solicitudEnviada(prestador.nombreCompleto)
            _uiState.update { it.copy(enviando = false, enviada = ok, errorEnvio = !ok) }
        }
    }

    companion object {
        const val DESCRIPCION_MINIMA = 10
        const val DESCRIPCION_MAXIMA = 500
        const val TELEFONO_DIGITOS = 9
    }
}
