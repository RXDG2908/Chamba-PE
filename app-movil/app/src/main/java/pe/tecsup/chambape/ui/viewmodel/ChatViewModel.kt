package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.data.repository.ChatRepository
import pe.tecsup.chambape.domain.model.Chat
import pe.tecsup.chambape.domain.model.ErrorDatos
import pe.tecsup.chambape.domain.model.TipoError

// ---------- Estado ----------

data class ChatUiState(
    val chat: Chat? = null,
    /** Error al consultar; si ya hay mensajes se siguen mostrando y se reintenta solo. */
    val error: TipoError? = null,
    val texto: String = "",
    val enviando: Boolean = false,
    val errorEnvio: Boolean = false,
)

/**
 * Chat de una solicitud aceptada. Consulta los mensajes cada [intervaloMs] (como el seguimiento,
 * sin WebSocket) mientras la pantalla existe; un fallo no corta la consulta, se reintenta en la
 * siguiente vuelta.
 */
class ChatViewModel(
    private val solicitudId: Int,
    private val repository: ChatRepository,
    private val intervaloMs: Long = 5_000,
) : ViewModel() {
    private val _uiState = MutableStateFlow(ChatUiState())
    val uiState: StateFlow<ChatUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            while (true) {
                consultar()
                delay(intervaloMs)
            }
        }
    }

    private suspend fun consultar() {
        try {
            val chat = repository.consultar(solicitudId)
            _uiState.update { it.copy(chat = chat, error = null) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: ErrorDatos) {
            _uiState.update { it.copy(error = e.tipo) }
        }
    }

    fun cambiarTexto(v: String) = _uiState.update { it.copy(texto = v.take(MAXIMO), errorEnvio = false) }

    fun enviar() {
        val estado = _uiState.value
        val texto = estado.texto
        if (texto.isBlank() || estado.enviando || estado.chat?.activo != true) return
        _uiState.update { it.copy(enviando = true, errorEnvio = false) }
        viewModelScope.launch {
            try {
                val mensaje = repository.enviar(solicitudId, texto)
                _uiState.update { actual ->
                    val chat = actual.chat?.let { c ->
                        if (c.mensajes.any { it.id == mensaje.id }) c else c.copy(mensajes = c.mensajes + mensaje)
                    }
                    actual.copy(chat = chat, texto = "", enviando = false)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: ErrorDatos) {
                _uiState.update { it.copy(enviando = false, errorEnvio = true) }
                // Puede que el servicio haya finalizado: se trae el estado al momento.
                consultar()
            }
        }
    }

    companion object {
        const val MAXIMO = 500
    }
}
