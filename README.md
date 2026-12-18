# Ficha de Matrícula — Liceo Municipal San Pedro

Sistema de matrículas Django (ficha.liceosp.cl): ficha por estudiante, matrículas
anuales por curso, flujo público de apoderado, generación de PDFs (ReportLab),
gestión de usuarios con roles y permisos por nivel (Básica/Media).

**Stack:** Django 5.2 LTS · Python 3.12 · MySQL (prod) / SQLite (local·tests) ·
Whitenoise · Gunicorn · Docker + Traefik.

---

## 1. Desarrollo local

```bash
./run.sh
```

Ese script único hace todo: usa SQLite automáticamente, migra la base local,
crea un usuario admin de desarrollo y deja el servidor en **http://127.0.0.1:8000**.

- **Login de desarrollo** → RUT: `11111111-1` · clave: `admin1234` (solo BD local,
  cámbiala con "perfil usuario"). Es independiente de los usuarios reales del servidor.
- La BD local es `db.sqlite3` en la raíz; bórrala para partir limpio y corre `./run.sh` de nuevo.
- Si necesitas otros usuarios de prueba (cualquier rol):
  ```bash
  DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py shell -c \
    "from app.models import Usuarios; Usuarios.objects.create_user(run='99999999-9', nombre='Profe', apellido='Test', password='clave1234', rol='PROFESOR')"
  ```

Pasos manuales (si prefieres, equivale a lo que hace `run.sh`):

```bash
# 1) Entorno virtual (Python 3.12)
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements-local.txt

# 2) Configura tu .env
cp .env.example .env
# → genera una clave: python -c "import secrets; print(secrets.token_urlsafe(50))"

# 3) Migra y arranca en modo local (sin MySQL):
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py migrate
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py runserver
```

mysqlclient solo compila bien dentro de Docker... o instalalo local con Homebrew
(`brew install mysql-client` + `pip install mysqlclient`) — ya está hecho en el
venv actual. Para correr local (y tests), fuerza SQLite con la variable
`DB_ENGINE`; `settings.py` la soporta nativamente (o usa directamente `./run.sh`,
que ya lo hace por ti):

```bash
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py migrate
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py runserver
```

La interfaz **Campus claro** comparte estilos en `app/static/app/css/campus.css`
y navegación, pestañas y formularios por pasos en `app/static/app/js/campus.js`.
Los formularios mantienen sus campos y validación del servidor; sin JavaScript
se muestran completos. Al cambiar clases de Tailwind o su paleta, recompila el
CSS antes de construir Docker:

```bash
npx tailwindcss -i tailwind.input.css -o app/static/app/css/tailwind.css --minify
```

En **Configuración → Año y cursos → Cursos y grupos** puedes crear nombres
libres de hasta 100 caracteres (por ejemplo, Retirado o Pruebas), con letra
opcional. El año debe estar visible para consultar su nómina. Crear un grupo
«Retirado» no registra un retiro: ese movimiento se hace desde la ficha.
Los grupos personalizados requieren permisos sobre Básica y Media para los
usuarios que no son administradores. La promoción al clonar se aplica solo a
los niveles escolares de las sugerencias; para copiar grupos conserva la opción
«Promover curso automáticamente» desmarcada.

Estructura principal:

| Ruta | Rol |
|---|---|
| `app/views/` | Paquete de vistas por dominio (`_common.py` tiene helpers e importaciones compartidas) |
| `app/roles.py` | Roles, permisos por nivel y filtros de queryset |
| `app/models.py` | Modelos: Estudiante, MatriculaAnual, Curso, Usuarios, permisos… |
| `matriculas_lsp/settings.py` | Config por variables de entorno (falla si falta algo) |
| `matriculas_lsp/settings_test.py` | Settings de tests (SQLite `:memory:`) |

**⚠ Con la BD de producción.** Existe un segundo modo: trabajar local pero
leyendo/escribiendo la MySQL real del hosting:

```bash
./run_prod.sh      # runserver contra la MySQL real (NO aplica migraciones)
./migrate_prod.sh  # aplica migraciones pendientes a producción (pide confirmación)
```

Con `run_prod.sh` inicias sesión con un usuario **real** de producción.

- Cada cambio que hagas en la app toca datos reales: no borres estudiantes de verdad.
- `run.sh` y `run_prod.sh` no se interfieren: `run.sh` SIEMPRE fuerza la
  BD SQLite local (`db.sqlite3`); `run_prod.sh` toma el motor del `.env` (MySQL).
- Estado revisado 25-oct-2026: MySQL 5.7.44, solo migración pendiente `0030`
  (inofensiva, no genera SQL).

> Nota: `views_monolito_backup.py` (raíz) es el respaldo del viejo `views.py`
> de 4.5k líneas; referencia histórica, no se ejecuta.

## 2. Tests

Nunca apuntan a la MySQL real (usan SQLite en memoria):

```bash
DJANGO_SETTINGS_MODULE=matriculas_lsp.settings_test .venv/bin/python manage.py test app -v 1
# Pruebas de formularios JavaScript (Node.js, sin dependencias adicionales):
node --test app/tests_js/*.test.cjs
```

Cubren: modelo/permisos de usuario, decoradores de rol, helpers de RUT/fecha,
seed y clonación de años con promoción de curso, login, y smoke-test de PDFs.

También incluyen regresiones de acceso por nivel y acción, cierre del registro
público, rollback de matrículas y restauración CSV/JSON con antecedentes anuales.

### Permisos, importación y antecedentes anuales

- Solo administradores y superusuarios pueden importar, exportar y modificar años.
  `is_staff` por sí solo no concede esos permisos. Los demás usuarios necesitan
  permisos explícitos de Básica/Media para consultar, editar o imprimir.
- El registro público comprueba que esté habilitado y exige una sesión de
  apoderado activo para inscribir alumnos.
- Las exportaciones de usuarios excluyen contraseñas. Los usuarios nuevos
  importados quedan sin contraseña utilizable; un administrador debe asignarla.
  CSV/JSON no reemplaza un respaldo completo de la base de datos y los archivos.
- La importación de un archivo es atómica: cualquier fila inválida revierte
  todos los cambios. La validación sin guardar comprueba los mismos datos.
- La migración `0032` agrega antecedentes anuales y reconoce las copias que ya
  tenían datos. No reconstruye datos históricos inexistentes ni corrige cursos
  antiguos asignados al año equivocado. Las fichas sin copia anual muestran un aviso.
- `.dockerignore` excluye secretos, bases y respaldos del paquete Docker.

## 3. Migraciones

```bash
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py makemigrations app
# verificar estado sin cambiar nada:
DB_ENGINE=django.db.backends.sqlite3 .venv/bin/python manage.py makemigrations app --check --dry-run
```

En el servidor, el contenedor ya corre `migrate` al arrancar (docker-compose),
así que no hace falta ejecutarlo a mano — solo asegúrate de que el `.env` del
servidor exista antes de `docker compose up -d`.

## 4. Despliegue (checklist)

1. **Crear/actualizar `.env` en el servidor** (raíz del proyecto, junto al `docker-compose.yml`).
   El compose lo inyecta vía `env_file`. Sin este archivo el contenedor **no arranca**
   (settings con fail-fast). Valores requeridos:
   - `DJANGO_SECRET_KEY` → **una nueva**, no la del `.env` local
   - `DJANGO_DEBUG=False`
   - `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT`
   - `ALLOWED_HOSTS=ficha.liceosp.cl`
   - `CSRF_TRUSTED_ORIGINS=https://ficha.liceosp.cl`
   - `SECURE_COOKIES=True` (producción va tras TLS de Traefik)

2. **Rotar la contraseña de MySQL en cPanel/hosting** — la clave original quedó
   expuesta en el código fuente (vieja SECRET_KEY + password en el zip).
   Cambiarla en la BD y reflejarla en el `.env` del servidor.

3. Reconstruir y subir:
   ```bash
   docker compose build && docker compose up -d
   docker compose logs -f web   # verás migrate + collectstatic + gunicorn
   ```

4. Verificar: login en `https://ficha.liceosp.cl`, generación de un PDF,
   y panel de configuración.

5. **Nota de infraestructura (MySQL 5.7):** el hosting actual corre MySQL
   **5.7.44**, y Django 5.2 exige oficialmente 8.0.11+. El proyecto incluye el
   backend relajado `matriculas_lsp/db/mysql57/` que se activa automáticamente
   al usar `DB_ENGINE=mysql` (local o Docker) — no hay que configurar nada,
   pero pide al hosting migrar a **MySQL 8 / MariaDB 10.4+** cuanto antes:
   5.7 no recibe parches de seguridad desde oct-2023.

## 5. Decisiones de seguridad ya aplicadas

- Ningún secreto en el código: todo por `.env`; si falta algo, el proceso
  termina con mensaje claro en vez de seguir con credenciales por defecto.
- `DEBUG` por variable de entorno (`DJANGO_DEBUG`), cookies `Secure` en producción.
- `eliminar_usuario` exige rol ADMINISTRADOR (antes podía eliminar cualquier usuario logueado).
- `editar_usuario` hashea la contraseña con `set_password` (antes quedaba texto plano).
- `imprimir_estudiantes_por_curso` requiere sesión + rol permitido (antes era pública).

## 6. Retiros, reincorporaciones y actividad

- En la ficha, **Historial escolar** permite registrar retiros y reincorporaciones
  con fecha, motivo, solicitante, observaciones y funcionario responsable. Cada
  movimiento conserva una copia de la ficha. Un regreso en otro año crea su matrícula
  y conserva el estado Retirado en el año anterior.
- Las acciones exigen permiso de edición en los niveles de origen y destino.
  Los formularios, importaciones y copias no pueden reactivar a un retirado sin
  registrar su reincorporación. Los listados incluyen el filtro **Retirados**.
- **Registro de actividad**, visible para administradores, guarda accesos, consultas
  de fichas, guardados, movimientos, cambios administrativos, importaciones,
  exportaciones e impresiones. Permite filtrar por usuario, acción y fechas.
  Conserva el nombre del responsable aunque se elimine su cuenta. Guarda nombres
  de campos enviados, no sus valores personales, contraseñas ni archivos.
- Los registros comienzan al aplicar la migración `0033_retiros_y_actividad`;
  no reconstruyen acciones anteriores. Las escrituras desde scripts externos o SQL
  directo no pasan por el registro HTTP. El administrador de la base conserva
  control sobre sus tablas; el portal no ofrece borrar o editar estos historiales.
- Docker ejecuta `migrate` al iniciar. Para una instalación manual:
  `python manage.py migrate` antes de arrancar la nueva versión. No se requiere
  ninguna dependencia adicional.

## 7. Eliminación de matrículas y gestión de usuarios

- Los administradores pueden usar **Eliminar de este año** desde la ficha o el
  listado de matrículas. Requiere un motivo y conserva la matrícula, sus datos,
  la fecha y el nombre del responsable. No elimina al estudiante de otros años.
- En **Matrículas por año → Ver matrículas eliminadas** se consultan las copias
  conservadas. La ficha muestra estos registros en **Historial escolar**.
  No participan en las nóminas, conteos del año ni fuentes de clonación.
  Guardados, movimientos, importaciones y copias no pueden reactivarlas.
- Django Admin no ofrece eliminación física de estudiantes o matrículas. Los
  metadatos de eliminación no se modifican mediante importación CSV/JSON; para
  restaurar una copia completa con historial se necesita el respaldo de la BD.
- **Mi equipo** permite crear y eliminar usuarios con confirmación. No permite
  eliminar la cuenta propia; solo un Super Admin elimina otro Super Admin.
  La actividad y los nombres de los responsables de matrículas se conservan.
- La clave inicial puede ser cualquier texto no vacío, incluido `12345678`.
  Solo a las cuentas nuevas se les pregunta al primer ingreso si desean cambiarla.
  Elegir **No** conserva la clave y cierra la pregunta; elegir **Sí** permite
  escribir y confirmar una nueva clave, manteniendo la sesión iniciada.
- La migración `0035` añade los metadatos y el indicador de cambio opcional. Las
  cuentas existentes conservan su ingreso habitual. No requiere dependencias nuevas.

## Documentos por estudiante

En la ficha, pestaña **Documentos**, los usuarios con permiso de edición pueden
agregar un nombre y un archivo de hasta **10 MB**: PDF, JPG/JPEG, PNG, Word
**.docx** o Excel **.xlsx**. Cada carga conserva fecha y nombre del responsable;
los documentos pertenecen al estudiante y permanecen al eliminar una matrícula
anual o al eliminar el usuario que los subió. Se descargan como adjuntos con los
permisos de consulta del curso actual. Los formatos antiguos .doc/.xls no están
admitidos; conviértelos a .docx/.xlsx o PDF.

La migración **0036_documentos_privados** agrega el responsable y cambia el
almacenamiento. Las cargas nuevas se guardan en `private_documents/`, fuera de
`MEDIA_ROOT`, con nombres aleatorios y sin URL pública. Docker conserva esta
carpeta en el volumen **documents_data**. Los archivos previos en
`media/documentos_estudiantes/` continúan descargándose mediante la ficha;
Django bloquea su ruta pública incluso con DEBUG. No configures un servidor
externo para publicar esa carpeta de documentos anteriores.

**Respaldos:** guarda la BD junto con **documents_data** y **media_data**. Los
CSV/JSON no incluyen los archivos. No uses `docker compose down -v` para
actualizar, porque elimina los volúmenes. El control de formato y tamaño no
reemplaza un antivirus; el contenido de los archivos no se interpreta ni se
previsualiza en la aplicación.

## Fecha de matrícula al imprimir un curso

Desde **Estudiantes** o **Cursos y niveles**, selecciona el curso y pulsa
**PDF del curso**. Puedes elegir una fecha y confirmar **Guardar fecha y
descargar PDF**: la fecha reemplaza la de todos los estudiantes activos incluidos
en esa impresión y queda visible en sus fichas del año seleccionado. Las fechas
de otros años se conservan, y los estudiantes retirados o las matrículas eliminadas
no se modifican. Una matrícula de 2027 puede tener fecha de diciembre de 2026.

Cambiar la fecha requiere permisos de impresión y edición sobre el curso y los
estudiantes incluidos. **Descargar con fechas actuales** permite imprimir sin
cambiar registros. Si falla la generación del PDF, se revierte el cambio de fecha.
La operación queda en Registro de actividad con el usuario, curso/año y cantidad.

### Fotografiar un documento desde el celular

En **Ficha → Documentos**, escribe el nombre y pulsa **Tomar fotografía**.
La captura nativa solicita preferentemente la cámara trasera; el navegador puede
ofrecer un selector de imágenes según el dispositivo. Revisa la vista previa y
confirma con **Guardar documento**. **Quitar fotografía** permite descartarla;
también puedes elegir otro archivo antes de guardar. Nada se sube automáticamente.

Se admiten fotos JPG/PNG de hasta 10 MB con los permisos y almacenamiento privado
existentes. La selección de cámara utiliza HTML Media Capture; no necesita
getUserMedia ni dependencias nuevas. No convierte HEIC ni realiza escaneo/OCR.

## Datos administrativos en Historial escolar

La ficha muestra los datos de la matrícula del año consultado: **Matriculado por**
(nombre y rol conservados), **Fecha de matrícula**, **Registrada en el sistema**,
**Origen del registro** y **Última modificación** con responsable, momento y campos
que cambiaron. El origen distingue matrícula manual, registro de apoderado,
importación, copia de matrícula/ficha y reincorporación. Cuando registra un
apoderado se identifica como tal, sin atribuirle un rol de funcionario.

La migración **0037_historial_administrativo** deja vacíos los metadatos originales
de las matrículas ya existentes; la interfaz indica **No registrado**. No intenta
reconstruirlos desde el responsable actual ni desde la fecha elegida de matrícula.
Las altas posteriores conservan su instante de registro, y los cambios de datos
no reemplazan su responsable, rol ni origen originales. Cambiar roles o eliminar
cuentas tampoco borra los nombres guardados. Los cambios realizados fuera de una
solicitud pueden conservar su momento sin atribuirse a un funcionario desconocido.

En **Observaciones administrativas → Agregar observación**, quienes tienen
permiso de consulta y edición sobre el curso anual y el curso actual pueden
agregar hasta 2.000 caracteres. La nota conserva autor, rol y fecha y queda para
consulta; no hay edición ni eliminación de notas. Las matrículas eliminadas solo
se consultan. Las observaciones pertenecen a su matrícula anual y no se copian
cuando se clona otro año.

La última modificación identifica campos efectivamente guardados, sin almacenar
sus valores personales en los logs. Una operación que falla revierte también los
metadatos; guardar los mismos datos no cambia la fecha de modificación. Adjuntar
un documento o una nota tiene su propio registro y no se presenta como edición
de los campos anuales.

CSV/JSON no puede imponer estos metadatos protegidos y sus exportaciones ordinarias
no incluyen las notas ni la procedencia administrativa. Para conservar o restaurar
el historial completo se requiere el respaldo SQL de la base de datos; una
restauración SQL no reconstruye datos históricos que no estuvieran registrados.
