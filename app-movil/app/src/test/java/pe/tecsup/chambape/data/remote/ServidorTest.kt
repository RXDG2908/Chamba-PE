package pe.tecsup.chambape.data.remote

import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ServidorTest {

    @Test
    fun `el link de Cloudflare sin esquema pasa a https`() {
        assertEquals("https://abc-def.trycloudflare.com/", Servidor.normalizar("abc-def.trycloudflare.com"))
        assertEquals("https://abc-def.trycloudflare.com/", Servidor.normalizar("  https://abc-def.trycloudflare.com/  "))
    }

    @Test
    fun `se queda solo con esquema host y puerto`() {
        assertEquals("https://abc.trycloudflare.com/", Servidor.normalizar("https://abc.trycloudflare.com/resultados?x=1#y"))
        assertEquals("http://127.0.0.1:8080/", Servidor.normalizar("http://127.0.0.1:8080"))
        assertEquals("http://localhost:8000/", Servidor.normalizar("http://localhost:8000/api/"))
    }

    @Test
    fun `lo que no es un servidor se rechaza`() {
        assertNull(Servidor.normalizar(""))
        assertNull(Servidor.normalizar("   "))
        assertNull(Servidor.normalizar("hola"))
        assertNull(Servidor.normalizar("abc .trycloudflare.com"))
        assertNull(Servidor.normalizar("ftp://abc.trycloudflare.com"))
    }

    @Test
    fun `para mostrar se quita https y la barra`() {
        assertEquals("abc.trycloudflare.com", Servidor.corto("https://abc.trycloudflare.com/"))
        assertEquals("http://127.0.0.1:8080", Servidor.corto("http://127.0.0.1:8080/"))
    }

    @Test
    fun `cada peticion va al servidor elegido con la misma ruta`() {
        var elegido = "https://abc.trycloudflare.com/"
        val vistas = mutableListOf<String>()
        // Último interceptor: anota la URL y responde sin red.
        val anotar = Interceptor { chain ->
            vistas += chain.request().url.toString()
            Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(200).message("OK")
                .body("{}".toResponseBody()).build()
        }
        val cliente = OkHttpClient.Builder().addInterceptor(InterceptorServidor { elegido }).addInterceptor(anotar).build()

        cliente.newCall(Request.Builder().url("http://127.0.0.1:8080/api/prestadores/rubros/?x=1").build()).execute().close()
        elegido = "http://10.0.2.2:8000/"
        cliente.newCall(Request.Builder().url("http://127.0.0.1:8080/api/usuarios/yo/").build()).execute().close()

        assertEquals(
            listOf("https://abc.trycloudflare.com/api/prestadores/rubros/?x=1", "http://10.0.2.2:8000/api/usuarios/yo/"),
            vistas,
        )
    }
}
