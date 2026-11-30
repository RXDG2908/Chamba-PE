package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.device.BuscadorDirecciones
import pe.tecsup.chambape.device.Coordenadas
import pe.tecsup.chambape.device.Direccion
import pe.tecsup.chambape.device.UbicacionProvider

// ---------- Estado ----------

sealed interface EstadoSugerencias {
    data object Inicial : EstadoSugerencias
    data object Buscando : EstadoSugerencias
    data class Lista(val direcciones: List<Direccion>) : EstadoSugerencias
    data object SinResultados : EstadoSugerencias
}

data class SelectorUiState(
    val texto: String = "",
    val sugerencias: EstadoSugerencias = EstadoSugerencias.Inicial,
    val ubicando: Boolean = false,
    val sinUbicacion: Boolean = false,
    /** Dirección bajo el alfiler del mapa; null mientras se le busca nombre. */
    val puntoMapa: Direccion? = null,
    val nombrandoPunto: Boolean = false,
)

/**
 * Convierte lo que el cliente sabe (una calle, su distrito, «aquí estoy», un punto en el mapa)
 * en una [Direccion]. Nunca le pide coordenadas. Lo usan Buscar y «Mi dirección» en Perfil.
 */
class SelectorUbicacionViewModel(
    private val buscador: BuscadorDirecciones,
    private val ubicacion: UbicacionProvider,
) : ViewModel() {
    private val _uiState = MutableStateFlow(SelectorUiState())
    val uiState: StateFlow<SelectorUiState> = _uiState.asStateFlow()

    private val _elegida = Channel<Direccion>(Channel.BUFFERED)
    /** Cada lugar que la persona confirma; la pantalla lo usa y cierra la hoja. */
    val elegida: Flow<Direccion> = _elegida.receiveAsFlow()

    private var busqueda: Job? = null
    private var nombrePunto: Job? = null

    fun escribir(texto: String) {
        _uiState.update { it.copy(texto = texto) }
        busqueda?.cancel()
        if (texto.trim().length < MINIMO_LETRAS) {
            _uiState.update { it.copy(sugerencias = EstadoSugerencias.Inicial) }
            return
        }
        busqueda = viewModelScope.launch {
            delay(ESPERA_TECLEO_MS) // no se consulta por cada letra
            _uiState.update { it.copy(sugerencias = EstadoSugerencias.Buscando) }
            val lista = buscador.buscar(texto)
            _uiState.update {
                it.copy(sugerencias = if (lista.isEmpty()) EstadoSugerencias.SinResultados else EstadoSugerencias.Lista(lista))
            }
        }
    }

    fun elegir(direccion: Direccion) {
        _elegida.trySend(direccion)
    }

    fun usarMiUbicacion() {
        if (_uiState.value.ubicando) return
        _uiState.update { it.copy(ubicando = true, sinUbicacion = false) }
        viewModelScope.launch {
            val punto = ubicacion.actual()
            if (punto == null) {
                _uiState.update { it.copy(ubicando = false, sinUbicacion = true) }
                return@launch
            }
            val direccion = buscador.nombrar(punto) ?: Direccion("", "", punto)
            _uiState.update { it.copy(ubicando = false) }
            elegir(direccion.copy(coordenadas = punto))
        }
    }

    fun permisoDenegado() = _uiState.update { it.copy(sinUbicacion = true) }

    /** El mapa se detuvo: se busca la calle bajo el alfiler. */
    fun moverMapa(punto: Coordenadas) {
        nombrePunto?.cancel()
        _uiState.update { it.copy(nombrandoPunto = true) }
        nombrePunto = viewModelScope.launch {
            val direccion = buscador.nombrar(punto) ?: Direccion("", "", punto)
            _uiState.update { it.copy(puntoMapa = direccion.copy(coordenadas = punto), nombrandoPunto = false) }
        }
    }

    fun confirmarMapa() {
        val punto = _uiState.value.puntoMapa ?: return
        if (_uiState.value.nombrandoPunto) return
        elegir(punto)
    }

    /** Al volver a abrir la hoja se empieza limpio. */
    fun reiniciar() {
        busqueda?.cancel()
        nombrePunto?.cancel()
        _uiState.value = SelectorUiState()
    }

    private companion object {
        const val MINIMO_LETRAS = 3
        const val ESPERA_TECLEO_MS = 350L
    }
}
