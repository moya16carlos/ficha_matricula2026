"""Procedencia y cambios administrativos de cada matrícula, sin valores personales."""
from contextvars import ContextVar

from django.utils import timezone

solicitud_actual = ContextVar('solicitud_matricula', default=None)
CAMPOS_REGISTRO = ('registrada_en', 'matriculado_por_nombre', 'matriculado_por_rol', 'origen_registro')
CAMPOS_MODIFICACION = ('modificada_en', 'modificada_por_nombre', 'modificada_por_rol', 'campos_modificados')
CAMPOS_ADMINISTRATIVOS = CAMPOS_REGISTRO + CAMPOS_MODIFICACION
ORIGENES_REGISTRO = [
    ('MANUAL', 'Matrícula manual'), ('APODERADO', 'Registro de apoderado'),
    ('IMPORTACION', 'Importación'), ('COPIA', 'Copia de matrícula / ficha'),
    ('REINCORPORACION', 'Reincorporación'),
]


def responsable_y_origen(matricula):
    request = solicitud_actual.get()
    if not request or request.method != 'POST':
        return '', '', '', True
    match = getattr(request, 'resolver_match', None)
    ruta = match.url_name if match else ''
    if ruta == 'eliminar_estudiante_anio' or (ruta == 'movimiento_estudiante' and request.POST.get('tipo') == 'RETIRO'):
        return '', '', '', False
    if ruta == 'registro_alumno':
        return (matricula.estudiante.quien_matricula or ''), 'Apoderado', 'APODERADO', True
    user = request.user
    if not user.is_authenticated:
        return '', '', '', True
    nombre = f'{user.nombre} {user.apellido}'.strip()[:150]
    origen = 'MANUAL'
    if ruta in ('import_datos_panel', 'importar_sql_dump'):
        origen = 'IMPORTACION'
    elif ruta in ('api_clone_anio', 'api_clone_curso_a_curso', 'api_seed_estudiantes_a_anio'):
        origen = 'COPIA'
    elif ruta == 'movimiento_estudiante' and request.POST.get('tipo') == 'REINCORPORACION':
        origen = 'REINCORPORACION'
    return nombre, user.get_rol_display(), origen, True


def preparar_administracion(matricula, anterior, update_fields=None):
    nombre, rol, origen, original_conocido = responsable_y_origen(matricula)
    if anterior is None:
        matricula.registrada_en = timezone.now() if original_conocido else None
        matricula.matriculado_por_nombre = nombre
        matricula.matriculado_por_rol = rol
        matricula.origen_registro = origen
        matricula.modificada_en = None
        matricula.modificada_por_nombre = matricula.modificada_por_rol = ''
        matricula.campos_modificados = []
        return update_fields

    # Las copias, importaciones y guardados posteriores no reescriben su procedencia.
    for campo in CAMPOS_ADMINISTRATIVOS:
        setattr(matricula, campo, anterior[campo])
    campos = sorted(
        campo.name for campo in matricula._meta.fields
        if campo.name not in (*CAMPOS_ADMINISTRATIVOS, 'id', 'datos_congelados')
        and (update_fields is None or campo.name in update_fields or campo.attname in update_fields)
        and getattr(matricula, campo.attname) != anterior[campo.attname]
    )
    if campos:
        request = solicitud_actual.get()
        if request and request.method == 'POST' and request.user.is_authenticated:
            nombre = f'{request.user.nombre} {request.user.apellido}'.strip()[:150]
            rol = request.user.get_rol_display()
        matricula.modificada_en = timezone.now()
        matricula.modificada_por_nombre = nombre
        matricula.modificada_por_rol = rol
        matricula.campos_modificados = campos
        if update_fields is not None:
            return set(update_fields) | set(CAMPOS_MODIFICACION)
    return update_fields
