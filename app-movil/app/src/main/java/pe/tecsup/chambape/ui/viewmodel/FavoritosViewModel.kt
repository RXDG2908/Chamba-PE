package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import pe.tecsup.chambape.data.repository.PrestadorRepository
import pe.tecsup.chambape.domain.model.Prestador

class FavoritosViewModel(private val prestadores: PrestadorRepository) : ViewModel() {
    /** null mientras Room responde por primera vez. */
    val favoritos: StateFlow<List<Prestador>?> =
        prestadores.favoritos().stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)

    fun quitar(prestadorId: Int) {
        viewModelScope.launch { prestadores.alternarFavorito(prestadorId) }
    }
}
