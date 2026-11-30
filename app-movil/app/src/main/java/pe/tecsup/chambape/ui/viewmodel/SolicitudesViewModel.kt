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
import pe.tecsup.chambape.data.repository.SolicitudRepository
import pe.tecsup.chambape.domain.model.EstadoSolicitud
import pe.tecsup.chambape.domain.model.Sesion
import pe.tecsup.chambape.domain.model.Solicitud

data class SolicitudesUiState(
    val cargando: Boolean = true,
    val solicitudes: List<Solicitud> = emptyList(),
    val error: Boolean = false,
    val respondiendoId: Int? = null,
    val errorRespuesta: Boolean = false,
)

class SolicitudesViewModel(
    private val sesion: Sesion,
    private val repository: SolicitudRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(SolicitudesUiState())
    val uiState: StateFlow<SolicitudesUiState> = _uiState.asStateFlow()

    init {
        observar()
    }

    fun reintentar() = observar()

    private fun observar() {
        _uiState.update { it.copy(cargando = true, error = false) }
        viewModelScope.launch {
            repository.deLaSesion(sesion)
                .catch { _uiState.update { it.copy(cargando = false, error = true) } }
                .collect { lista -> _uiState.update { it.copy(cargando = false, solicitudes = ordenarSolicitudes(lista), error = false) } }
        }
    }

    fun responder(solicitudId: Int, aceptar: Boolean) = accion(solicitudId) { repository.responder(solicitudId, aceptar) }

    /** HU-11: el prestador pasa el servicio a la etapa siguiente. */
    fun avanzar(solicitudId: Int, estado: EstadoSolicitud) = accion(solicitudId) { repository.avanzar(solicitudId, estado) }

    /** HU-12: el cliente califica el servicio finalizado (1 a 5 estrellas). */
    fun calificar(solicitudId: Int, estrellas: Int, comentario: String) =
        accion(solicitudId) { repository.calificar(solicitudId, estrellas, comentario) }

    private fun accion(solicitudId: Int, ejecutar: suspend () -> Unit) {
        if (_uiState.value.respondiendoId != null) return
        _uiState.update { it.copy(respondiendoId = solicitudId, errorRespuesta = false) }
        viewModelScope.launch {
            val ok = try {
                ejecutar()
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                false
            }
            _uiState.update { it.copy(respondiendoId = null, errorRespuesta = !ok) }
        }
    }
}

/**
 * Las que siguen en curso (pendiente, confirmada, en camino, en servicio) van primero; las
 * finalizadas y rechazadas, al final. Dentro de cada grupo se respeta el orden del servidor.
 */
internal fun ordenarSolicitudes(lista: List<Solicitud>): List<Solicitud> =
    lista.sortedBy { it.estado == EstadoSolicitud.FINALIZADA || it.estado == EstadoSolicitud.RECHAZADA }
