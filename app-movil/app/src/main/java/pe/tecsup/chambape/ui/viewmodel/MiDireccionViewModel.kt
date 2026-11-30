package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow
import pe.tecsup.chambape.data.local.AlmacenDireccion
import pe.tecsup.chambape.device.Direccion

class MiDireccionViewModel(private val almacen: AlmacenDireccion) : ViewModel() {
    val guardada: StateFlow<Direccion?> = almacen.guardada
    fun guardar(direccion: Direccion?) = almacen.guardar(direccion)
}
