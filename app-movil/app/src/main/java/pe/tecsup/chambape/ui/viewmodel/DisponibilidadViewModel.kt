package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import pe.tecsup.chambape.data.repository.DisponibilidadRepository
import pe.tecsup.chambape.domain.model.Disponibilidad
import pe.tecsup.chambape.domain.model.ErrorDatos
import pe.tecsup.chambape.domain.model.TipoError

data class DisponibilidadUiState(
    val cargando: Boolean = true,
    val datos: Disponibilidad? = null,
    val errorCarga: TipoError? = null,
    val guardando: Boolean = false,
    val errorGuardado: Boolean = false,
)

class DisponibilidadViewModel(private val repository: DisponibilidadRepository) : ViewModel() {
    private val _uiState = MutableStateFlow(DisponibilidadUiState())
    val uiState: StateFlow<DisponibilidadUiState> = _uiState.asStateFlow()

    init {
        cargar()
    }

    fun cargar() {
        _uiState.update { it.copy(cargando = true, errorCarga = null) }
        viewModelScope.launch {
            _uiState.update {
                try {
                    it.copy(cargando = false, datos = repository.consultar())
                } catch (e: ErrorDatos) {
                    it.copy(cargando = false, errorCarga = e.tipo)
                }
            }
        }
    }

    fun alternar() {
        val actual = _uiState.value
        val datos = actual.datos ?: return
        if (actual.guardando) return
        _uiState.update { it.copy(guardando = true, errorGuardado = false) }
        viewModelScope.launch {
            // El interruptor solo cambia cuando el servidor confirma: un fallo no deja un estado ficticio.
            val nuevo = try {
                repository.cambiar(!datos.disponible)
            } catch (e: ErrorDatos) {
                null
            }
            _uiState.update { it.copy(guardando = false, datos = nuevo ?: it.datos, errorGuardado = nuevo == null) }
        }
    }
}
