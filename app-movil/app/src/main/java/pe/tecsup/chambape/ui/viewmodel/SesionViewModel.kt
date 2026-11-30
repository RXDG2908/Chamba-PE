package pe.tecsup.chambape.ui.viewmodel

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import pe.tecsup.chambape.data.auth.AuthRepository
import pe.tecsup.chambape.data.local.AlmacenDireccion
import pe.tecsup.chambape.device.Direccion
import pe.tecsup.chambape.domain.model.EstadoSesion

/**
 * Estado de la sesión para la raíz de la app: decide entre ingreso y zona privada, y cierra la
 * sesión. Así la pantalla raíz, igual que las demás, solo habla con un ViewModel.
 */
class SesionViewModel(
    private val auth: AuthRepository,
    private val almacenDireccion: AlmacenDireccion,
    private val ubicacionSesion: MutableStateFlow<Direccion?>,
) : ViewModel() {
    val sesion: StateFlow<EstadoSesion> = auth.sesion

    /** La dirección es de la cuenta: otra persona que entre en este celular no la hereda. */
    fun cerrarSesion() {
        almacenDireccion.guardar(null)
        ubicacionSesion.value = null
        auth.cerrarSesion()
    }
}
