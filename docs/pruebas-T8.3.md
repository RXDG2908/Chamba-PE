# T8.3 · Entrega del push real en un celular · 30/11/2026

David Valcarcel. Cierra la medición que quedó sin concluir el 26/11 ([informe anterior](pruebas-celular-26-11.md)).

## Condiciones

| | |
|---|---|
| Código | `main` en `1e7b1f3` (con el chat #80 y la validación de punta a punta) |
| Teléfono | Samsung Galaxy A13 (Android 14, Chrome), por USB con `adb reverse tcp:5199` |
| Servidores | Django de `main` en `127.0.0.1:8033` con SQLite temporal y cuentas ficticias; web de `main` en `localhost:5199` con todo `/api` hacia ese Django |
| Firebase | Proyecto del equipo `chamba-pe-c043f`; cuenta de servicio guardada fuera del repositorio |
| Envío | El cliente ficticio inicia sesión (desde el 27/11 solo un cliente con sesión puede solicitar) y envía la solicitud por la API |
| Medida | Desde que el cliente envía la solicitud hasta la hora (`when`) del aviso en Android, leída con `adb shell dumpsys notification` y corregida por la diferencia de reloj PC–celular (ida y vuelta de adb < 200 ms) |
| Enlace USB | Se comprueba `adb reverse --list` **antes de cada envío** y se restablece si se perdió (la causa probable del 26/11). No se perdió ninguna vez |

## Resultados

| Situación | Enviados | Recibidos | Mín | Mediana | Máx | > 5 s |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Pantalla apagada | 10 | 10 | 0,51 s | 0,57 s | 0,86 s | 0 |
| Chrome en segundo plano | 10 | 10 | 0,46 s | 0,60 s | 0,97 s | 0 |
| Chrome en primer plano | 10 | 10 | 0,53 s | 0,63 s | 1,85 s | 0 |
| **Total** | **30** | **30** | | | | **0** |

Datos de cada envío: [evidencias/t8.3-push-30-11.jsonl](evidencias/t8.3-push-30-11.jsonl) (solicitudes 5 a 34). El máximo de primer plano (1,85 s) es el primer envío de la tanda, cuando la respuesta HTTP también tardó más (1,4 s).

**Criterio de HU-8 «la notificación llega en menos de 5 s»: se cumple en las tres situaciones, con la pantalla apagada incluida.** Es una muestra de 30 envíos en un teléfono y una red; no es una garantía para todos los dispositivos.

## Hallazgo al preparar la prueba

Los dos primeros envíos de prueba no mostraron aviso aunque FCM sí los entregó (el service worker consultó `/api/usuarios/yo/` en menos de 1 s). Chrome todavía guardaba 13 avisos de la prueba del 26/11 con etiquetas `solicitud-1`, `solicitud-2`…, y como la base temporal nueva volvió a empezar en la solicitud 1, el worker vio un aviso con la misma etiqueta y no mostró otro (es su protección contra duplicados). Se cerraron esos avisos viejos y desde entonces llegaron todos.

No afecta a la app real: en una misma base los ID de solicitud no se repiten. Solo pasa al probar con una base que se reinicia; antes de una prueba así, hay que cerrar los avisos del navegador.

## Desde el aviso, aceptar o rechazar

Con el celular desbloqueado se tocó el aviso de la solicitud 34: se abrió su detalle (`GET /api/servicios/solicitudes/recibidas/34/`, 200) con los botones Aceptar y Rechazar. **Segundo criterio de HU-8: se cumple.** El mismo recorrido lo cubren las pruebas Playwright de HU-8 (11/11) y las del worker (clic simulado).

**T8.3 queda terminada y HU-8 cumple sus dos criterios de aceptación.**
