from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from app.auditoria import nombre_usuario, registrar
from app.models import Estudiante, MatriculaAnual
from app.roles import ADMIN


@transaction.atomic
def eliminar_matricula_anual(request, estudiante_id, anio, motivo):
    if not request.user.is_authenticated or not (request.user.rol == ADMIN or request.user.is_superuser):
        raise PermissionDenied('Solo un administrador puede eliminar una matrícula.')
    if not motivo.strip() or len(motivo) > 500:
        raise ValidationError('Indica un motivo de hasta 500 caracteres.')
    estudiante = Estudiante.objects.select_for_update().select_related('curso').get(pk=estudiante_id)
    ma = MatriculaAnual.objects.select_for_update().filter(estudiante=estudiante, anio=anio).first()
    if ma and ma.eliminada_en:
        raise ValidationError('La matrícula de este año ya está eliminada.')
    if not ma:
        if estudiante.curso.anio != anio:
            raise ValidationError('El estudiante no tiene matrícula en el año seleccionado.')
        ma = MatriculaAnual(estudiante=estudiante, anio=anio, **MatriculaAnual.defaults_desde_estudiante(estudiante))
    ma._registrando_eliminacion = True
    ma.eliminada_en = timezone.now()
    ma.eliminada_por_nombre = nombre_usuario(request.user)
    ma.motivo_eliminacion = motivo.strip()
    ma.save()
    registrar(request, 'Eliminar matrícula del año', f'Estudiante #{estudiante.pk} · {anio}', codigo=302)
    request.audit_registrado = True
    return ma
