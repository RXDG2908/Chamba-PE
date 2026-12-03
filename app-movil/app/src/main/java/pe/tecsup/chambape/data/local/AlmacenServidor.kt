package pe.tecsup.chambape.data.local

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/** El servidor elegido en el teléfono. Sin elección, el de la compilación (BuildConfig.API_BASE_URL). */
interface AlmacenServidor {
    val porDefecto: String
    val actual: StateFlow<String>
    /** Guarda una URL ya normalizada; null vuelve al servidor por defecto. */
    fun guardar(url: String?)
}

class AlmacenServidorPreferencias(context: Context, override val porDefecto: String) : AlmacenServidor {
    private val prefs = context.getSharedPreferences("servidor", Context.MODE_PRIVATE)
    private val estado = MutableStateFlow(prefs.getString(CLAVE, null) ?: porDefecto)
    override val actual: StateFlow<String> = estado.asStateFlow()

    override fun guardar(url: String?) {
        prefs.edit().apply { if (url == null) remove(CLAVE) else putString(CLAVE, url) }.apply()
        estado.value = url ?: porDefecto
    }

    private companion object { const val CLAVE = "url" }
}
