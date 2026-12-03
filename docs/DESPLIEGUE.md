# Despliegue de ChambaPE en un servidor

Guía para publicar ChambaPE en un servidor Linux con dominio propio y HTTPS. Instala los tres componentes del proyecto en **una sola máquina**:

| Componente | Qué hace en producción | Puerto interno |
|---|---|:---:|
| Web React (`web-portal/`) | Se compila una vez a archivos estáticos que sirve Nginx | — |
| Django (`backend/django/`) | Cuentas, verificación de identidad, certificados y administración. Crea las tablas | 8000 (Gunicorn) |
| Spring Boot (`backend/spring/`) | Back End de usuario: búsqueda, recomendación, solicitudes, seguimiento, chat, disponibilidad y calificaciones | 8080 |
| Nginx | Único punto de entrada (80/443): reparte cada ruta al componente que le toca | 80 · 443 |

![Diagrama de despliegue](diagramas/despliegue.png)

> **Probada el 02/12/2026** sobre `main` (bd80d0d) en un Linux limpio con esta misma configuración (Nginx, Gunicorn, el `.jar` de Spring y la web compilada, sin HTTPS): Nginx sirve la web, el panel de Django y sus estilos; un cliente se registra en Django y Spring acepta esa misma sesión y su token CSRF a través de Nginx.

> **Por qué todo en un mismo dominio.** La web entra a Spring con la misma sesión de Django (cookie `sessionid` y token CSRF). Si la web, Django y Spring quedaran en dominios distintos, el navegador no mandaría esa cookie. Nginx hace en producción lo mismo que el proxy de Vite en desarrollo (`web-portal/vite.config.js`).

---

## 1. Requisitos

| Recurso | Mínimo | Comentario |
|---|---|---|
| Servidor | Ubuntu 24.04 LTS, 2 vCPU, **4 GB de RAM**, 25 GB de disco | Con 2 GB funciona todo menos la lectura del DNI con EasyOCR, que carga PyTorch |
| Dominio | Un registro DNS tipo **A** apuntando a la IP del servidor | En esta guía: `chambape.ejemplo.pe` |
| Puertos abiertos | 22 (SSH), 80 y 443 | 8000 y 8080 quedan cerrados al exterior |
| Credenciales | Cuenta de servicio de Firebase (JSON) y claves web de Firebase y Google Maps | Opcionales: sin ellas no hay push ni Google Maps (la web usa OpenStreetMap) |

Proveedores que sirven: cualquier VPS (DigitalOcean, AWS Lightsail o EC2, Azure, Google Cloud, Contabo) o una máquina virtual del instituto.

## 2. Preparar el servidor

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git nginx python3 python3-venv python3-pip openjdk-21-jdk-headless \
                    certbot python3-certbot-nginx curl
# Node.js 22 (para compilar la web)
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs

# Usuario sin privilegios que corre la aplicación
sudo adduser --system --group --home /srv/chamba-pe chamba
sudo -u chamba git clone https://github.com/RXDG2908/Chamba-PE.git /srv/chamba-pe/app
```

Comprobar versiones: `python3 --version` (3.10 o más), `java -version` (21), `node --version` (20 o más).

## 3. Variables de entorno

Un solo archivo para Django y Spring, fuera del repositorio y legible solo por el usuario `chamba`:

```bash
sudo install -o chamba -g chamba -m 600 /dev/null /srv/chamba-pe/chamba.env
sudo nano /srv/chamba-pe/chamba.env
```

```ini
# --- Django ---
DJANGO_DEBUG=false
# Generar con: python3 -c "import secrets; print(secrets.token_urlsafe(50))"
DJANGO_SECRET_KEY=pegar-aqui-una-clave-larga-y-aleatoria
DJANGO_ALLOWED_HOSTS=chambape.ejemplo.pe
DJANGO_CSRF_ORIGENES_EXTRA=https://chambape.ejemplo.pe

# --- Spring (misma clave y mismo origen: lee la sesión de Django) ---
CSRF_TRUSTED_ORIGINS=https://chambape.ejemplo.pe
SPRING_DATASOURCE_URL=jdbc:sqlite:/srv/chamba-pe/app/backend/django/db.sqlite3?busy_timeout=5000

# --- Firebase (opcional) ---
FCM_ENABLED=false
FIREBASE_PROJECT_ID=chamba-pe-c043f
FIREBASE_AUTH_PROJECT_ID=chamba-pe-c043f
GOOGLE_APPLICATION_CREDENTIALS=/srv/chamba-pe/firebase-service-account.json
```

| Variable | Obligatoria | Para qué |
|---|:---:|---|
| `DJANGO_SECRET_KEY` | Sí | Firma sesiones y CSRF. **Debe ser la misma en Django y Spring**; si no, Spring no reconoce la sesión y responde 403 |
| `DJANGO_ALLOWED_HOSTS` | Sí | Dominio desde el que Django acepta peticiones |
| `DJANGO_CSRF_ORIGENES_EXTRA` · `CSRF_TRUSTED_ORIGINS` | Sí | Origen `https://` de la web para los `POST` con sesión (Django y Spring) |
| `SPRING_DATASOURCE_URL` | Sí | Ruta absoluta a la base que crea Django (Spring no crea tablas) |
| `FCM_ENABLED`, `FIREBASE_*`, `GOOGLE_APPLICATION_CREDENTIALS` | No | Notificaciones push (HU-8) y acceso de la app Android con token de Firebase |

> Nunca subir este archivo ni el JSON de Firebase al repositorio.

## 4. Django con Gunicorn

```bash
cd /srv/chamba-pe/app
sudo -u chamba python3 -m venv /srv/chamba-pe/venv
sudo -u chamba /srv/chamba-pe/venv/bin/pip install -r backend/django/requirements.txt gunicorn

# Crear las tablas y el administrador (con las variables cargadas)
cd backend/django
sudo -u chamba bash -c 'set -a; . /srv/chamba-pe/chamba.env; set +a; \
  /srv/chamba-pe/venv/bin/python manage.py migrate && \
  /srv/chamba-pe/venv/bin/python manage.py createsuperuser'

# Modelos de reconocimiento facial de OpenCV (HU-20; no se versionan)
sudo -u chamba bash -c 'set -a; . /srv/chamba-pe/chamba.env; set +a; \
  /srv/chamba-pe/venv/bin/python manage.py descargar_modelos_faciales'
```

`/etc/systemd/system/chamba-django.service`:

```ini
[Unit]
Description=ChambaPE - Django (Gunicorn)
After=network.target

[Service]
User=chamba
Group=chamba
WorkingDirectory=/srv/chamba-pe/app/backend/django
EnvironmentFile=/srv/chamba-pe/chamba.env
# timeout alto: la lectura del DNI (EasyOCR) tarda la primera vez que carga el modelo
ExecStart=/srv/chamba-pe/venv/bin/gunicorn core.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 120
Restart=always

[Install]
WantedBy=multi-user.target
```

## 5. Spring Boot

```bash
cd /srv/chamba-pe/app/backend/spring
sudo -u chamba ./mvnw -DskipTests package      # genera target/chambape-usuario-0.1.0.jar
```

`/etc/systemd/system/chamba-spring.service`:

```ini
[Unit]
Description=ChambaPE - Spring Boot (Back End de usuario)
After=network.target chamba-django.service

[Service]
User=chamba
Group=chamba
WorkingDirectory=/srv/chamba-pe/app/backend/spring
EnvironmentFile=/srv/chamba-pe/chamba.env
ExecStart=/usr/bin/java -Xmx512m -jar target/chambape-usuario-0.1.0.jar --server.address=127.0.0.1
Restart=always

[Install]
WantedBy=multi-user.target
```

Encender los dos servicios y dejarlos activos al reiniciar:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now chamba-django chamba-spring
sudo systemctl status chamba-django chamba-spring
```

## 6. Web React

Las claves de Firebase web y Google Maps se incrustan al compilar. Crear `web-portal/.env.production` (no se versiona) con lo que haga falta:

```ini
VITE_GOOGLE_MAPS_API_KEY=
VITE_GOOGLE_MAPS_MAP_ID=
VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_MESSAGING_SENDER_ID=
VITE_FIREBASE_APP_ID=
VITE_FIREBASE_VAPID_KEY=
```

```bash
cd /srv/chamba-pe/app/web-portal
sudo -u chamba npm ci
sudo -u chamba npm run build        # deja la web en web-portal/dist/
```

En la clave de Google Maps (Google Cloud → Credenciales) agregar `https://chambape.ejemplo.pe/*` como sitio permitido.

## 7. Nginx

`/etc/nginx/sites-available/chambape`. El orden de los bloques reproduce el proxy de Vite: primero las rutas de Spring, después el resto de `/api` a Django.

```nginx
server {
    listen 80;
    server_name chambape.ejemplo.pe;

    root /srv/chamba-pe/app/web-portal/dist;
    index index.html;
    client_max_body_size 10M;          # certificados (5 MB) y fotos del DNI y la selfie

    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;

    # 1) Back End de usuario (Spring Boot): mismas rutas que vite.config.js
    location ~ ^/api/(prestadores/(rubros|buscar)|ia/recomendacion|servicios/(solicitudes|notificaciones/token)|usuarios/disponibilidad|calificaciones)/ {
        proxy_pass http://127.0.0.1:8080;
    }

    # 2) Todo lo demás de la API y el panel de Django
    location /api/   { proxy_pass http://127.0.0.1:8000; }
    location /admin/ { proxy_pass http://127.0.0.1:8000; }

    # 3) Archivos subidos (certificados, fotos de perfil). Las fotos del DNI van a una carpeta privada sin URL.
    location /media/ { alias /srv/chamba-pe/app/backend/django/media/; }

    # 4) Estilos del panel de Django y de DRF (con DEBUG apagado Django no los sirve)
    location /static/admin/ {
        alias /srv/chamba-pe/venv/lib/python3.12/site-packages/django/contrib/admin/static/admin/;
    }
    location /static/rest_framework/ {
        alias /srv/chamba-pe/venv/lib/python3.12/site-packages/rest_framework/static/rest_framework/;
    }

    # 5) Web React: rutas del navegador (/resultados, /prestador, /administracion...) vuelven a index.html
    location / {
        try_files $uri $uri/ /index.html;
    }

    # El service worker de las notificaciones no debe quedar en caché
    location = /firebase-messaging-sw.js { add_header Cache-Control "no-cache"; }
}
```

> Cambiar `python3.12` por la versión que muestre `ls /srv/chamba-pe/venv/lib/`.

```bash
sudo ln -s /etc/nginx/sites-available/chambape /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx

# Permiso de lectura para Nginx sobre la web y los archivos subidos
sudo chmod 755 /srv/chamba-pe /srv/chamba-pe/app
```

## 8. HTTPS

```bash
sudo certbot --nginx -d chambape.ejemplo.pe
```

Certbot agrega el bloque `listen 443 ssl`, redirige el puerto 80 a HTTPS y deja programada la renovación del certificado. Las notificaciones push del navegador y la cámara (DNI y selfie) **solo funcionan con HTTPS**.

## 9. Comprobar que funciona

```bash
curl -s https://chambape.ejemplo.pe/api/prestadores/rubros/ | head -c 200   # responde Spring
curl -s -o /dev/null -w "%{http_code}\n" https://chambape.ejemplo.pe/api/usuarios/yo/   # 403 sin sesión = Django OK
curl -s -o /dev/null -w "%{http_code}\n" https://chambape.ejemplo.pe/resultados        # 200 = React OK
```

En el navegador:

1. Entrar a `https://chambape.ejemplo.pe/admin/` con el superusuario y crear los rubros si la base está vacía.
2. Registrar un prestador, subir un certificado, aprobarlo desde `/administracion/revisiones` y activar su disponibilidad.
3. Crear una cuenta de cliente, buscar el rubro y enviar la solicitud. El prestador la acepta y avanza los estados (Confirmado → En camino → En servicio → Finalizada); el cliente lo ve en *Mis servicios* y califica.

## 10. App Android apuntando al servidor

La app recibe la dirección del servidor al compilar (ver [app-movil/README.md](../app-movil/README.md)):

```bash
cd app-movil
./gradlew assembleDebug -Pchambape.apiBaseUrl=https://chambape.ejemplo.pe/
```

El APK queda en `app-movil/app/build/outputs/apk/debug/`. La app usa el mismo proyecto de Firebase (`google-services.json`) para iniciar sesión.

## 11. Actualizar a una versión nueva

```bash
cd /srv/chamba-pe/app
sudo -u chamba git pull
sudo -u chamba /srv/chamba-pe/venv/bin/pip install -r backend/django/requirements.txt
sudo -u chamba bash -c 'set -a; . /srv/chamba-pe/chamba.env; set +a; cd backend/django && /srv/chamba-pe/venv/bin/python manage.py migrate'
(cd backend/spring && sudo -u chamba ./mvnw -DskipTests package)
(cd web-portal && sudo -u chamba npm ci && sudo -u chamba npm run build)
sudo systemctl restart chamba-django chamba-spring
```

Siempre `migrate` **antes** de reiniciar Spring: Django es dueño de las tablas y Spring espera encontrarlas.

## 12. Copia de seguridad

```bash
# Base de datos y archivos subidos (incluye la carpeta privada del DNI)
sudo -u chamba sqlite3 /srv/chamba-pe/app/backend/django/db.sqlite3 ".backup '/srv/chamba-pe/respaldo-$(date +%F).sqlite3'"
sudo tar czf /srv/chamba-pe/media-$(date +%F).tgz -C /srv/chamba-pe/app/backend/django media privado 2>/dev/null
```

## 13. Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| 403 *CSRF verification failed* al iniciar sesión | El dominio `https://` no está en `DJANGO_CSRF_ORIGENES_EXTRA` o `CSRF_TRUSTED_ORIGINS` | Agregarlo en `chamba.env` y reiniciar los dos servicios |
| La búsqueda funciona pero «Mis servicios» responde 403 | Django y Spring tienen `DJANGO_SECRET_KEY` distinta | Usar el mismo `chamba.env` en los dos servicios |
| 400 *Bad Request* en todo Django | Falta el dominio en `DJANGO_ALLOWED_HOSTS` | Agregarlo y reiniciar `chamba-django` |
| 502 *Bad Gateway* | Uno de los servicios está caído | `sudo journalctl -u chamba-spring -n 50` (o `chamba-django`) |
| Spring no arranca: *no such table* | No se corrió `migrate` o la ruta de `SPRING_DATASOURCE_URL` está mal | Correr `migrate` y revisar la ruta absoluta |
| 404 al recargar `/resultados` | Falta `try_files ... /index.html` en Nginx | Revisar el bloque `location /` |
| *database is locked* con mucha carga | SQLite admite un solo escritor | Ver la sección siguiente |

## 14. Con más usuarios: PostgreSQL

SQLite alcanza para la demostración y para un uso moderado (la prueba de estrés del proyecto mostró el quiebre entre 1000 y 1500 usuarios simultáneos en una PC). Para más carga:

1. Instalar PostgreSQL 16 y crear la base y el usuario `chamba`.
2. **Spring ya está listo:** `SPRING_PROFILES_ACTIVE=postgres` y `SPRING_DATASOURCE_URL=jdbc:postgresql://127.0.0.1:5432/chamba` con `SPRING_DATASOURCE_USERNAME` y `SPRING_DATASOURCE_PASSWORD` (archivo `application-postgres.properties`).
3. **Django necesita un cambio de código:** hoy `core/settings.py` tiene SQLite fijo. Hay que leer la base de variables de entorno (motor `django.db.backends.postgresql`), agregar `psycopg[binary]` a `requirements.txt` y correr `migrate` contra la base nueva.
