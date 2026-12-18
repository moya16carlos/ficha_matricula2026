import io
import tempfile
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse
from django.conf.urls.static import static
from types import ModuleType
from app.urls import media_publica

from app.forms import DocumentoEstudianteForm
from app.models import DocumentoEstudiante, RegistroActividad
from app.test_regresiones import RegresionesBase


PDF = b'%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\n%%EOF'


def office(extension, macro=False, printer=False):
    stream = io.BytesIO()
    part, kind = ('word/document.xml', 'wordprocessingml.document') if extension == 'docx' else ('xl/workbook.xml', 'spreadsheetml.sheet')
    with ZipFile(stream, 'w') as archive:
        archive.writestr('[Content_Types].xml', f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/{part}" ContentType="application/vnd.openxmlformats-officedocument.{kind}.main+xml"/></Types>')
        archive.writestr(part, '<document/>' if extension == 'docx' else '<workbook/>')
        if printer:
            archive.writestr(part.split('/')[0] + '/printerSettings/printerSettings1.bin', b'printer settings')
        if macro:
            archive.writestr('word/vbaProject.bin', b'macro')
    return stream.getvalue()


def upload(name='ficha.pdf', content=PDF):
    return SimpleUploadedFile(name, content, content_type='application/octet-stream')


class FormularioDocumentoTests(SimpleTestCase):
    def form(self, name='ficha.pdf', content=PDF):
        return DocumentoEstudianteForm({'nombre': 'Ficha médica'}, {'archivo': upload(name, content)})

    def test_admite_pdf_imagenes_y_office_moderno(self):
        files = [('ficha.pdf', PDF), ('informe.DOCX', office('docx')), ('datos.xlsx', office('xlsx')), ('impresion.docx', office('docx', printer=True)), ('impresion.xlsx', office('xlsx', printer=True))]
        for extension, fmt in [('png', 'PNG'), ('jpg', 'JPEG'), ('jpeg', 'JPEG')]:
            stream = io.BytesIO()
            Image.new('RGB', (2, 2)).save(stream, format=fmt)
            files.append((f'foto.{extension}', stream.getvalue()))
        for name, content in files:
            with self.subTest(name=name):
                form = self.form(name, content)
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data['archivo'].tell(), 0)

    def test_rechaza_falsos_vacios_y_tipos_no_permitidos(self):
        for name, content in [('f.pdf', b'<script>mal</script>'), ('f.png', PDF), ('f.docx', PDF), ('f.xlsx', office('docx')), ('f.docx', office('docx', macro=True)), ('f.exe', PDF), ('f.doc', PDF), ('f.pdf', b'')]:
            with self.subTest(name=name, content=content[:10]):
                self.assertFalse(self.form(name, content).is_valid())
        self.assertFalse(DocumentoEstudianteForm({'nombre': '   '}, {'archivo': upload()}).is_valid())
        self.assertFalse(DocumentoEstudianteForm({'nombre': 'Ficha'}).is_valid())

    def test_limite_diez_mb(self):
        self.assertTrue(self.form(content=PDF + b' ' * (10 * 1024 * 1024 - len(PDF))).is_valid())
        self.assertFalse(self.form(content=PDF + b' ' * (10 * 1024 * 1024)).is_valid())


class DocumentosEstudianteTests(RegresionesBase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='documentos-test-')
        self.addCleanup(self.directory.cleanup)
        self.private = Path(self.directory.name) / 'privados'
        self.media_root = Path(self.directory.name) / 'media'
        self.settings_override = override_settings(PRIVATE_DOCUMENTS_ROOT=self.private, MEDIA_ROOT=self.media_root)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.client.force_login(self.admin)
        self.url = reverse('detalles_estudiante', args=[self.est.pk]) + '?anio=2026'

    def subir(self):
        return self.client.post(self.url, {'nombre': 'Ficha médica', 'archivo': upload()})

    def test_subida_privada_listado_descarga_y_auditoria(self):
        response = self.subir()
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith('anio=2026#documentos'))
        doc = DocumentoEstudiante.objects.get()
        self.assertEqual(doc.subido_por_nombre, 'Test Administrador')
        self.assertTrue(Path(doc.archivo.path).is_relative_to(self.private))
        self.assertFalse(self.media_root.exists())
        with self.assertRaises(ValueError):
            _ = doc.archivo.url
        self.assertNotIn('ficha', doc.archivo.name)
        self.assertContains(self.client.get(self.url), 'Ficha médica')
        self.assertContains(self.client.get(self.url), 'Test Administrador')
        response = self.client.get(reverse('descargar_documento', args=[doc.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn('.pdf', response['Content-Disposition'])
        self.assertEqual(b''.join(response.streaming_content), PDF)
        log = RegistroActividad.objects.get(accion='Subir documento')
        self.assertEqual(log.resultado, 'Completado')
        self.assertNotIn('médica', log.objeto)

    def test_cargas_agregan_sin_reemplazar_y_permanecen_tras_eliminacion_anual(self):
        self.subir()
        self.subir()
        from app.gestion import eliminar_matricula_anual
        request = RequestFactory().post('/')
        request.user = self.admin
        eliminar_matricula_anual(request, self.est.pk, 2026, 'Prueba')
        self.assertEqual(DocumentoEstudiante.objects.filter(estudiante=self.est).count(), 2)
        for doc in DocumentoEstudiante.objects.all():
            self.assertTrue(Path(doc.archivo.path).exists())

    def test_validacion_fallida_muestra_error_sin_guardar(self):
        response = self.client.post(self.url, {'nombre': 'Ficha', 'archivo': upload('x.pdf', b'falso')})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'archivo', status_code=400)
        self.assertFalse(DocumentoEstudiante.objects.exists())
        self.assertEqual(RegistroActividad.objects.get(accion='Subir documento').resultado, 'Rechazado')

    def test_solo_consulta_no_puede_subir_y_sin_permisos_no_descarga(self):
        self.subir()
        doc = DocumentoEstudiante.objects.get()
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('descargar_documento', args=[doc.pk])).status_code, 403)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_view=True)
        self.assertNotContains(self.client.get(self.url), 'id_archivo')
        self.assertEqual(self.subir().status_code, 403)
        response = self.client.get(reverse('descargar_documento', args=[doc.pk]))
        self.assertEqual(response.status_code, 200)
        response.close()
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_edit=True)
        self.assertEqual(self.subir().status_code, 302)

    def test_anonimo_y_csrf_no_pueden_subir(self):
        anonymous = Client()
        self.assertEqual(anonymous.post(self.url, {'nombre': 'Ficha', 'archivo': upload()}).status_code, 302)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.admin)
        self.assertEqual(csrf.post(self.url, {'nombre': 'Ficha', 'archivo': upload()}).status_code, 403)
        self.assertFalse(DocumentoEstudiante.objects.exists())

    def test_documento_legacy_sigue_descargando_y_url_publica_no_abre(self):
        path = self.media_root / 'documentos_estudiantes/antiguo.pdf'
        path.parent.mkdir(parents=True)
        path.write_bytes(PDF)
        doc = DocumentoEstudiante.objects.create(estudiante=self.est, nombre='Antiguo', archivo='documentos_estudiantes/antiguo.pdf')
        response = self.client.get(reverse('descargar_documento', args=[doc.pk]))
        self.assertEqual(b''.join(response.streaming_content), PDF)
        with override_settings(DEBUG=True):
            urls = ModuleType('documentos_media_test')
            urls.urlpatterns = static('/media/', view=media_publica, document_root=self.media_root)
        with override_settings(ROOT_URLCONF=urls):
            for url in ['/media/documentos_estudiantes/antiguo.pdf', '/media//documentos_estudiantes/antiguo.pdf', '/media/otra/../documentos_estudiantes/antiguo.pdf']:
                with self.subTest(url=url):
                    self.assertEqual(Client().get(url).status_code, 404)
            public = self.media_root / 'fotos_perfil/publica.png'
            public.parent.mkdir(parents=True)
            public.write_bytes(b'publica')
            response = Client().get('/media/fotos_perfil/publica.png')
            self.assertEqual(response.status_code, 200)
            response.close()

    def test_archivo_ausente_devuelve_404(self):
        doc = DocumentoEstudiante.objects.create(estudiante=self.est, nombre='Ausente', archivo='documentos_estudiantes/no-existe.pdf')
        self.assertEqual(self.client.get(reverse('descargar_documento', args=[doc.pk])).status_code, 404)

    def test_responsable_se_conserva_tras_eliminar_usuario(self):
        self.subir()
        self.admin.delete()
        self.assertEqual(DocumentoEstudiante.objects.get().subido_por_nombre, 'Test Administrador')

    def test_fallo_de_almacenamiento_no_anuncia_exito(self):
        with patch('app.storage.DocumentoStorage._save', side_effect=OSError('Sin espacio')):
            response = self.subir()
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, 'No fue posible guardar', status_code=503)
        self.assertFalse(DocumentoEstudiante.objects.exists())
        self.assertEqual(RegistroActividad.objects.get(accion='Subir documento').resultado, 'Rechazado')

    def test_ofrece_camara_y_guarda_fotografia_con_los_permisos_existentes(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'Tomar fotografía')
        self.assertContains(response, 'capture="environment"')
        self.assertContains(response, 'accept="image/jpeg,image/png"')
        stream = io.BytesIO()
        Image.new('RGB', (3, 4)).save(stream, format='JPEG')
        response = self.client.post(self.url, {'nombre': 'Foto de ficha médica', 'archivo': upload('foto.jpg', stream.getvalue())})
        self.assertEqual(response.status_code, 302)
        doc = DocumentoEstudiante.objects.get()
        self.assertEqual(doc.subido_por_nombre, 'Test Administrador')
        self.assertTrue(doc.archivo.name.endswith('.jpg'))
        self.client.force_login(self.user)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_view=True)
        self.assertNotContains(self.client.get(self.url), 'data-document-camera-button')
