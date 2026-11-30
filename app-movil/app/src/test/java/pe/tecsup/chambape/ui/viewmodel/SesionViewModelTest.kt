package pe.tecsup.chambape.ui.viewmodel

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Test
import pe.tecsup.chambape.data.auth.AuthRepository
import pe.tecsup.chambape.data.local.AlmacenDireccionEnMemoria
import pe.tecsup.chambape.device.Coordenadas
import pe.tecsup.chambape.device.Direccion
import pe.tecsup.chambape.domain.model.EstadoSesion

private class AuthSesionFalsa : AuthRepository {
    val estado = MutableStateFlow<EstadoSesion>(EstadoSesion.SinSesion)
    override val sesion: StateFlow<EstadoSesion> = estado
    var cierres = 0

    override suspend fun ingresar(correo: String, clave: String) = Unit
    override suspend fun registrarCliente(nombre: String, correo: String, clave: String) = Unit
    override suspend fun registrarPrestador(
        nombre: String, correo: String, clave: String, registrarEnApi: suspend (token: String) -> Unit,
    ) = Unit
    override fun cerrarSesion() {
        cierres++
    }
    override suspend fun tokenDeAcceso(): String? = null
}

class SesionViewModelTest {
    private val casa = Direccion("Av. Lima 123", "Santa Anita", Coordenadas(-12.04, -76.97))

    @Test
    fun expone_la_sesion_del_repositorio() {
        val auth = AuthSesionFalsa()
        val vm = SesionViewModel(auth, AlmacenDireccionEnMemoria(), MutableStateFlow(null))
        assertSame(auth.sesion, vm.sesion)
        assertEquals(EstadoSesion.SinSesion, vm.sesion.value)
    }

    @Test
    fun cerrar_sesion_borra_la_direccion_y_cierra_la_cuenta() {
        val auth = AuthSesionFalsa()
        val almacen = AlmacenDireccionEnMemoria(casa)
        val ubicacion = MutableStateFlow<Direccion?>(casa)
        val vm = SesionViewModel(auth, almacen, ubicacion)

        vm.cerrarSesion()

        assertNull(almacen.guardada.value)
        assertNull(ubicacion.value)
        assertEquals(1, auth.cierres)
    }
}
