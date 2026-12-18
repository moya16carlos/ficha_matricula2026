from django.contrib import admin
from .administracion_matricula import CAMPOS_ADMINISTRATIVOS
from .models import AcademicYear, Curso, MatriculaAnual, Usuarios
from .models import Estudiante
from .models import Apoderado
from .models import ConfiguracionFirma, ConfiguracionMatricula
from django.utils.html import format_html

# Registrar el modelo Usuarios en el panel de administración
admin.site.register(Usuarios)
@admin.register(Estudiante)
class EstudianteAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False
admin.site.register(Apoderado)

@admin.register(ConfiguracionFirma)
class ConfiguracionFirmaAdmin(admin.ModelAdmin):
    list_display = ('nombre_director', 'vista_previa', 'activa')
    list_editable = ('activa',)
    readonly_fields = ('vista_previa',)
    search_fields = ('nombre_director',)
    list_filter = ('activa',)
    actions = ['marcar_como_activa']

    # Mostrar imagen en el listado y el detalle
    def vista_previa(self, obj):
        if obj.imagen_firma:
            return format_html(
                '<img src="{}" style="height:60px;object-fit:contain;border:1px solid #ccc;padding:4px;border-radius:6px;" />',
                obj.imagen_firma.url
            )
        return "—"
    vista_previa.short_description = "Vista previa"

    # Acción para marcar una firma como activa y desactivar las demás
    @admin.action(description="Marcar como activa (desactiva las demás)")
    def marcar_como_activa(self, request, queryset):
        seleccionadas = queryset.all()
        if not seleccionadas.exists():
            self.message_user(request, "No se seleccionó ninguna firma.")
            return
        # Dejamos activa solo la última seleccionada
        ConfiguracionFirma.objects.update(activa=False)
        activa = seleccionadas.last()
        activa.activa = True
        activa.save()
        self.message_user(request, f"La firma '{activa.nombre_director}' se ha marcado como activa.")


@admin.register(ConfiguracionMatricula)
class ConfiguracionMatriculaAdmin(admin.ModelAdmin):
    list_display = ('anio', 'titulo', 'activa')
    list_editable = ('activa',)
    search_fields = ('anio', 'titulo')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # Asegura una sola activa
        if obj.activa:
            ConfiguracionMatricula.objects.exclude(pk=obj.pk).update(activa=False)

@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ('nivel', 'letra', 'anio')
    list_filter = ('anio', 'nivel')
    search_fields = ('nivel', 'letra')
    ordering = ('anio', 'nivel', 'letra')



@admin.register(MatriculaAnual)
class MatriculaAnualAdmin(admin.ModelAdmin):
    readonly_fields = ('eliminada_en', 'eliminada_por_nombre', 'motivo_eliminacion') + CAMPOS_ADMINISTRATIVOS

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields) if obj and obj.eliminada_en else self.readonly_fields

    list_display = ('anio','estudiante','curso','estado')
    list_filter = ('anio','curso__nivel','estado')
    search_fields = ('estudiante__nombre_completo','estudiante__rut')


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ('anio', 'is_visible', 'is_default')
    list_editable = ('is_visible', 'is_default')
    search_fields = ('anio',)

from .models import MovimientoEstudiante, RegistroActividad


class HistorialSoloLecturaAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RegistroActividad)
class RegistroActividadAdmin(HistorialSoloLecturaAdmin):
    list_display = ('registrado_en', 'usuario_nombre', 'accion', 'objeto', 'resultado')
    list_filter = ('accion', 'resultado')
    search_fields = ('usuario_nombre', 'objeto')


@admin.register(MovimientoEstudiante)
class MovimientoEstudianteAdmin(HistorialSoloLecturaAdmin):
    list_display = ('estudiante', 'tipo', 'fecha', 'curso_descripcion', 'usuario_nombre')
    list_filter = ('tipo',)


from .models import ObservacionAdministrativa

@admin.register(ObservacionAdministrativa)
class ObservacionAdministrativaAdmin(HistorialSoloLecturaAdmin):
    list_display = ('matricula', 'registrada_en', 'autor_nombre', 'autor_rol')
