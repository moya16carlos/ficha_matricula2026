# app/forms.py

import io
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from xml.etree import ElementTree

from PIL import Image
from django import forms
from .models import AcademicYear, Apoderado, ConfiguracionMatricula, ConfiguracionSistema, Curso, DocumentoEstudiante, Estudiante, ConfiguracionFirma, Usuarios

class LoginForm(forms.Form):
    run = forms.CharField(
        max_length=9,
        label='RUT',
        widget=forms.TextInput(attrs={
            'placeholder': 'RUT',
            'required': True
        })
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Contraseña',
            'required': True
        })
    )

    def clean_run(self):
        run = self.cleaned_data.get('run', '').strip()
        # Aquí podrías agregar lógica de validación para asegurarte de que el RUT tiene el formato correcto.
        # Por ejemplo, podrías verificar si es un número válido, si tiene 9 dígitos, etc.
        # Esto es un ejemplo simple:
        if not run.isdigit() or len(run) not in [8, 9]:
            raise forms.ValidationError("El RUT debe contener entre 8 y 9 dígitos numéricos.")
        return run

class EstudianteForm(forms.ModelForm):
    fecha_nacimiento = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))  # Renderizar con un input de tipo date
    fecha_matricula = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))  # Renderizar con un input de tipo date
    class Meta:
        model = Estudiante
        fields = [
            'rut', 'nombre_completo', 'fecha_nacimiento', 'sexo','curso', 'nacionalidad', 'domicilio', 'comuna',
            'ascendencia_indigena', 'etnia', 'pertenece_al_pie', 'ha_repetido_curso', 'de_donde_viene',
            'nombre_madre', 'rut_madre', 'nivel_educacional_madre', 'ocupacion_madre', 'telefono_madre', 'email_madre',
            'nombre_padre', 'rut_padre', 'nivel_educacional_padre', 'ocupacion_padre', 'telefono_padre', 'email_padre',
            'nombre_apoderado', 'rut_apoderado', 'nivel_educacional_apoderado', 'ocupacion_apoderado', 'telefono_apoderado', 'email_apoderado',
            'fecha_nacimiento_apoderado',
            'vive_con', 'resolucion_judicial', 'problemas_salud', 'descripcion_problemas_salud', 'impide_educacion_fisica',
            'tipo_transporte', 'opta_religion', 'acepta_fotografias', 'fecha_matricula', 'parentesco_apoderado_suplente', 'seguro_salud_complementario'
        ]
    def __init__(self, *args, visible_years=None, selected_year=None, **kwargs):
        """
        visible_years: iterable de enteros con años visibles (si no viene, consulta AcademicYear)
        selected_year: si quieres forzar un año concreto (por GET ?anio=2026, por ejemplo)
        """
        super().__init__(*args, **kwargs)

        # 1) obtener años visibles
        if visible_years is None:
            visible_years = AcademicYear.objects.filter(is_visible=True).values_list('anio', flat=True)
        years = list(visible_years)  # asegúrate que es lista

        # 2) base queryset: cursos SOLO de años visibles
        qs = Curso.objects.filter(anio__in=years).order_by('anio', 'nivel', 'letra')

        # 3) si me pasas un año concreto en selected_year, filtro aún más
        if selected_year and str(selected_year).isdigit():
            qs = qs.filter(anio=int(selected_year))

        # aplicar al campo
        self.fields['curso'].queryset = qs
        self.fields['curso'].empty_label = '— Selecciona curso —'


#registro apoderado
class ApoderadoRegistroForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(), label="Contraseña")

    class Meta:
        model = Apoderado
        fields = ['run', 'nombre', 'apellido', 'email', 'password']


class ConfiguracionFirmaForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionFirma
        fields = ['nombre_director', 'imagen_firma', 'activa']
        widgets = {
            'nombre_director': forms.TextInput(attrs={'class': 'border bg-gray-100 text-black rounded-lg w-full px-3 py-2'}),
            'imagen_firma': forms.ClearableFileInput(attrs={'class': 'block w-full'}),
            'activa': forms.CheckboxInput(attrs={'class': 'h-4 w-4'}),
        }
        
class ConfiguracionMatriculaForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionMatricula
        fields = ['titulo', 'anio', 'subtitulo', 'activa']
        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'border bg-gray-100 text-black rounded-lg w-full px-3 py-2'}),
            'anio': forms.NumberInput(attrs={'class': 'border bg-gray-100 text-black rounded-lg w-full px-3 py-2'}),
            'subtitulo': forms.TextInput(attrs={'class': 'border bg-gray-100 text-black rounded-lg w-full px-3 py-2'}),
            'activa': forms.CheckboxInput(attrs={'class': 'h-4 w-4'}),
        }

class ConfiguracionSistemaForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionSistema
        fields = ['registro_apoderado_habilitado']
        widgets = {
            'registro_apoderado_habilitado': forms.CheckboxInput(attrs={
                'class': 'h-4 w-4 text-indigo-600 rounded'
            })
        }

class CursoForm(forms.ModelForm):
    anio = forms.IntegerField(label='Año académico', min_value=2000, max_value=2100)

    class Meta:
        model = Curso
        fields = ['nivel', 'letra', 'anio']
        labels = {'nivel': 'Nombre del curso o grupo', 'letra': 'Letra o sección (opcional)'}
        widgets = {
            'nivel': forms.TextInput(attrs={'list': 'nombres-cursos', 'placeholder': 'Ej.: 1° Básico, Retirado o Pruebas'}),
            'letra': forms.TextInput(attrs={'placeholder': 'Ej.: A o B'}),
        }

    def clean_nivel(self):
        nombre = ' '.join(self.cleaned_data['nivel'].split())
        return next((nivel for nivel, _ in Curso.NIVEL_CHOICES if nivel.casefold() == nombre.casefold()), nombre)

    def clean_letra(self):
        return (self.cleaned_data['letra'] or '').upper() or None


class CrearUsuarioForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'w-full border border-slate-300 rounded-lg px-3 py-2'

    run = forms.CharField(label='RUT', max_length=13)
    password = forms.CharField(label='Clave inicial', strip=False, widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    class Meta:
        model = Usuarios
        fields = ['run', 'nombre', 'apellido', 'email', 'rol']

    def clean_run(self):
        import re
        run = re.sub(r'[.\-\s]', '', self.cleaned_data['run']).upper()
        if not re.fullmatch(r'\d{7,8}[0-9K]', run):
            raise forms.ValidationError('Ingresa el RUT completo, con dígito verificador.')
        return run

    def clean_email(self):
        return self.cleaned_data.get('email') or None


class ClaveInicialForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'w-full border border-slate-300 rounded-lg px-3 py-2'

    opcion = forms.ChoiceField(choices=[('conservar', 'Conservar mi clave'), ('cambiar', 'Cambiar mi clave')])
    nueva_clave = forms.CharField(label='Nueva clave', strip=False, required=False, widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    confirmar_clave = forms.CharField(label='Repetir nueva clave', strip=False, required=False, widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    def clean(self):
        data = super().clean()
        if data.get('opcion') == 'cambiar':
            if not data.get('nueva_clave'):
                self.add_error('nueva_clave', 'La nueva clave no puede estar vacía.')
            elif data['nueva_clave'] != data.get('confirmar_clave'):
                self.add_error('confirmar_clave', 'Las claves no coinciden.')
        return data


class EliminarMatriculaForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'w-full border border-slate-300 rounded-lg px-3 py-2'

    anio = forms.IntegerField(min_value=2000, max_value=2100, widget=forms.HiddenInput)
    motivo = forms.CharField(label='Motivo de la eliminación', max_length=500, widget=forms.Textarea(attrs={'rows': 3}))


class DocumentoEstudianteForm(forms.ModelForm):
    class Meta:
        model = DocumentoEstudiante
        fields = ['nombre', 'archivo']
        labels = {'nombre': 'Nombre del documento', 'archivo': 'Archivo'}
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej.: Ficha médica 2026', 'class': 'campus-document-input'}),
            'archivo': forms.FileInput(attrs={'accept': '.pdf,.jpg,.jpeg,.png,.docx,.xlsx', 'class': 'campus-document-input', 'aria-describedby': 'documento-formatos'}),
        }

    def clean_archivo(self):
        archivo = self.cleaned_data['archivo']
        extension = Path(archivo.name).suffix.lower()
        if extension not in {'.pdf', '.jpg', '.jpeg', '.png', '.docx', '.xlsx'}:
            raise forms.ValidationError('Elige un PDF, JPG, PNG, Word (.docx) o Excel (.xlsx).')
        if archivo.size > 10 * 1024 * 1024:
            raise forms.ValidationError('El archivo supera el máximo de 10 MB.')
        try:
            if extension == '.pdf':
                # shortcut: verifica cabecera PDF, añadir antivirus si se exige análisis del contenido.
                valido = archivo.read(5) == b'%PDF-'
            elif extension in {'.jpg', '.jpeg', '.png'}:
                with Image.open(io.BytesIO(archivo.read())) as imagen:
                    valido = imagen.format == ('PNG' if extension == '.png' else 'JPEG')
                    imagen.verify()
            else:
                part, kind = ('word/document.xml', 'wordprocessingml.document') if extension == '.docx' else ('xl/workbook.xml', 'spreadsheetml.sheet')
                with ZipFile(archivo) as office:
                    entries = office.infolist()
                    if len(entries) > 2000 or sum(entry.file_size for entry in entries) > 50 * 1024 * 1024:
                        raise ValueError('Office demasiado grande al descomprimir')
                    if any('vbaproject' in entry.filename.lower() for entry in entries):
                        raise ValueError('Office con contenido activo')
                    metadata = ElementTree.fromstring(office.read('[Content_Types].xml'))
                    if any('macroenabled' in item.get('ContentType', '').lower() or 'vbaproject' in item.get('ContentType', '').lower() for item in metadata):
                        raise ValueError('Office con macros')
                    valido = any(item.get('PartName') == '/' + part and item.get('ContentType') == f'application/vnd.openxmlformats-officedocument.{kind}.main+xml' for item in metadata)
                    valido = valido and ElementTree.fromstring(office.read(part)).tag.rsplit('}', 1)[-1] == ('document' if extension == '.docx' else 'workbook')
            if not valido:
                raise ValueError('Formato no coincide')
        except (ValueError, OSError, SyntaxError, BadZipFile, KeyError, RuntimeError, NotImplementedError, zlib.error, Image.DecompressionBombError, ElementTree.ParseError):
            raise forms.ValidationError('El archivo no corresponde al formato indicado o está dañado.')
        finally:
            if not archivo.closed:
                archivo.seek(0)
        return archivo


class FechaMatriculaPdfForm(forms.Form):
    fecha_matricula = forms.DateField(
        label='Fecha de matrícula para el curso',
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'w-full border border-slate-300', 'aria-describedby': 'fecha-ayuda'}),
    )
