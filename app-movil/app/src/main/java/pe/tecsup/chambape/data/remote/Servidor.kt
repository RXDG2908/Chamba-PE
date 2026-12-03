package pe.tecsup.chambape.data.remote

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.Response

/**
 * El servidor al que habla la app se puede cambiar desde el teléfono (pantalla de ingreso), por
 * ejemplo al link público de Cloudflare de una demo, sin volver a compilar la APK.
 */
object Servidor {
    /**
     * Lo que escribe la persona, como URL base: «abc.trycloudflare.com» pasa a
     * «https://abc.trycloudflare.com/». Se queda solo con esquema, host y puerto. null si no sirve.
     */
    fun normalizar(texto: String): String? {
        var t = texto.trim()
        if (t.isEmpty() || t.any { it.isWhitespace() }) return null
        if (!t.contains("://")) t = "https://$t"
        val url = t.toHttpUrlOrNull() ?: return null
        if (!url.host.contains('.') && url.host != "localhost") return null
        return url.newBuilder().encodedPath("/").query(null).fragment(null).username("").password("").build().toString()
    }

    /** Para mostrar: sin «https://» ni la barra final. */
    fun corto(url: String): String = url.removePrefix("https://").removeSuffix("/")
}

/**
 * Manda cada petición al servidor elegido: cambia solo esquema, host y puerto; la ruta de la API
 * queda igual. Así Retrofit se crea una sola vez y el cambio rige desde la siguiente petición.
 */
class InterceptorServidor(private val actual: () -> String) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val pedido = chain.request()
        val destino = actual().toHttpUrlOrNull() ?: return chain.proceed(pedido)
        if (pedido.url.scheme == destino.scheme && pedido.url.host == destino.host && pedido.url.port == destino.port) {
            return chain.proceed(pedido)
        }
        val url = pedido.url.newBuilder().scheme(destino.scheme).host(destino.host).port(destino.port).build()
        return chain.proceed(pedido.newBuilder().url(url).build())
    }
}
