from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.contrib.messages import get_messages
from django.db import transaction
from django.core.files.uploadedfile import SimpleUploadedFile
import json
from django.test import Client, RequestFactory
from django.urls import reverse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from app.administracion_matricula import solicitud_actual
from app.models import AcademicYear, ConfiguracionSistema, Curso, MatriculaAnual, ObservacionAdministrativa
from app.test_regresiones import RegresionesBase
from app.tests import make_user


class AdministracionMatriculaTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)
        self.destino = Curso.objects.create(nivel='2° Básico', letra='A', anio=2027)

    @contextmanager
    def como(self, ruta='guardar_estudiante', user=None, **post):
        request = RequestFactory().post('/', post)
        request.user = user or self.admin
        request.resolver_match = SimpleNamespace(url_name=ruta, namespace='')
        token = solicitud_actual.set(request)
        try:
            yield request
        finally:
            solicitud_actual.reset(token)

    def crear(self, **kwargs):
        return MatriculaAnual.objects.create(estudiante=self.est, anio=2027,
            **dict(MatriculaAnual.defaults_desde_estudiante(self.est), curso=self.destino, **kwargs))

    def test_registro_manual_real_con_actor_rol_y_fecha_original(self):
        response = self.client.post(reverse('guardar_estudiante'), self.payload(curso=self.destino.pk, anio=2027, anio_filtro=2027), HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertIn(response.status_code, (200, 201))
        ma = MatriculaAnual.objects.get(estudiante=self.est, anio=2027)
        self.assertEqual(ma.matriculado_por_nombre, 'Test Administrador')
        self.assertEqual(ma.matriculado_por_rol, 'Administrador')
        self.assertEqual(ma.origen_registro, 'MANUAL')
        self.assertIsNotNone(ma.registrada_en)
        self.assertIsNone(ma.modificada_en)
        self.assertIsNone(solicitud_actual.get())

    def test_registro_publico_real_identifica_al_apoderado(self):
        self.client.logout()
        ConfiguracionSistema.objects.create(pk=1, registro_apoderado_habilitado=True)
        self.client.post(reverse('registro_apoderado'), {'run':'333333333','nombre':'Apoderada','apellido':'Test','email':'apoderada@example.com','password':'Prueba-123'})
        response = self.client.post(reverse('registro_alumno'), self.payload(rut='987654321'), HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 201)
        ma = MatriculaAnual.objects.get(estudiante__rut='987654321')
        self.assertEqual(ma.origen_registro, 'APODERADO')
        self.assertEqual(ma.matriculado_por_nombre, 'Apoderada Test')
        self.assertEqual(ma.matriculado_por_rol, 'Apoderado')

    def test_importacion_real_identifica_origen_y_exportacion_no_expone_metadatos(self):
        AcademicYear.objects.create(anio=2027)
        data = {'matriculas':[{'anio':2027,'rut':self.est.rut,'curso_nivel':'2° Básico','curso_letra':'A'}]}
        response = self.client.post(reverse('import_datos_panel'), {'archivo':SimpleUploadedFile('datos.json',json.dumps(data).encode()),'datasets':['matriculas'],'anio_destino':2027})
        self.assertEqual(response.status_code, 302)
        ma = MatriculaAnual.objects.get(estudiante=self.est,anio=2027)
        self.assertEqual(ma.origen_registro, 'IMPORTACION')
        self.assertEqual(ma.matriculado_por_nombre, 'Test Administrador')
        response = self.client.get(reverse('export_datos'), {'anio':2027,'formato':'json','datasets':['matriculas']})
        self.assertNotIn('matriculado_por_nombre', response.json()['matriculas'][0])

    def test_cambiar_rol_no_altera_el_rol_original_registrado(self):
        with self.como():
            ma = self.crear()
        self.admin.rol = 'DIRECTIVO'
        self.admin.save(update_fields=['rol'])
        ma.refresh_from_db()
        self.assertEqual(ma.matriculado_por_rol, 'Administrador')

    def test_cambio_fecha_conserva_registro_y_responsable_original(self):
        with self.como():
            ma = self.crear()
        original = ma.registrada_en
        otro = make_user('333333333', rol='DIRECTIVO')
        otro.permisos_nivel.update(can_view=True, can_edit=True, can_print=True)
        self.client.force_login(otro)
        response = self.client.post(reverse('imprimir_estudiantes_por_curso', args=[self.destino.pk]), {'fecha_matricula':'2026-12-17'})
        self.assertEqual(response.status_code, 200)
        response.close()
        ma.refresh_from_db()
        self.assertEqual(ma.registrada_en, original)
        self.assertEqual(ma.matriculado_por_nombre, 'Test Administrador')
        self.assertEqual(ma.modificada_por_nombre, 'Test Directivo')
        self.assertEqual(ma.modificada_por_rol, 'Directivo')
        self.assertEqual(ma.campos_modificados, ['fecha_matricula'])
        self.assertIn('Fecha de matrícula', ma.campos_modificados_etiquetas)

    def test_solo_registra_campos_guardados_y_no_cambia_al_guardar_lo_mismo(self):
        with self.como():
            self.ma.domicilio = 'No persistir'
            self.ma.fecha_matricula = date(2026, 12, 17)
            self.ma.save(update_fields=['fecha_matricula'])
        self.ma.refresh_from_db()
        fecha = self.ma.modificada_en
        self.assertEqual(self.ma.campos_modificados, ['fecha_matricula'])
        self.assertEqual(self.ma.domicilio, 'Domicilio original')
        with self.como(user=self.user):
            self.ma.save(update_fields=['fecha_matricula'])
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.modificada_en, fecha)
        self.assertEqual(self.ma.modificada_por_nombre, 'Test Administrador')

    def test_campos_originales_y_ultima_modificacion_no_se_pueden_suplantar(self):
        with self.como():
            ma = self.crear()
        original = ma.registrada_en
        ma.matriculado_por_nombre = 'Impostor'
        ma.origen_registro = 'IMPORTACION'
        ma.registrada_en = timezone.now()
        ma.modificada_por_nombre = 'Impostor'
        ma.campos_modificados = ['rut']
        with self.como():
            ma.save()
        ma.refresh_from_db()
        self.assertEqual(ma.matriculado_por_nombre, 'Test Administrador')
        self.assertEqual(ma.origen_registro, 'MANUAL')
        self.assertEqual(ma.registrada_en, original)
        self.assertEqual(ma.modificada_por_nombre, '')
        self.assertEqual(ma.campos_modificados, [])

    def test_origenes_publico_importacion_copia_y_reincorporacion(self):
        cases = [('registro_alumno', {}, 'APODERADO'), ('import_datos_panel', {}, 'IMPORTACION'),
                 ('api_clone_anio', {}, 'COPIA'), ('api_clone_curso_a_curso', {}, 'COPIA'),
                 ('movimiento_estudiante', {'tipo':'REINCORPORACION'}, 'REINCORPORACION')]
        for ruta, post, origen in cases:
            with self.subTest(origen=origen):
                with self.como(ruta, **post):
                    ma = self.crear()
                self.assertEqual(ma.origen_registro, origen)
                MatriculaAnual.objects.filter(pk=ma.pk).delete()

    def test_apoderado_no_se_inventa_funcionario(self):
        self.est.quien_matricula = 'Apoderada de prueba'
        self.est.save(update_fields=['quien_matricula'])
        with self.como('registro_alumno', user=AnonymousUser()):
            ma = self.crear()
        self.assertEqual(ma.matriculado_por_nombre, 'Apoderada de prueba')
        self.assertEqual(ma.matriculado_por_rol, 'Apoderado')

    def test_reincorporacion_real_en_otro_anio_registra_su_origen(self):
        from app.models import AcademicYear
        AcademicYear.objects.create(anio=2027)
        url=reverse('movimiento_estudiante',args=[self.est.pk])
        response=self.client.post(url, {'tipo':'RETIRO','anio':2026,'fecha':'2026-04-01','motivo':'Prueba de retiro'})
        self.assertEqual(response.status_code, 302)
        with patch('app.historial.timezone.localdate', return_value=date(2027,3,1)):
            response=self.client.post(url, {'tipo':'REINCORPORACION','anio':2027,'curso':self.destino.pk,'fecha':'2027-03-01','motivo':'Regreso'})
        self.assertEqual(response.status_code, 302)
        ma=MatriculaAnual.objects.get(estudiante=self.est,anio=2027)
        self.assertEqual(ma.origen_registro,'REINCORPORACION')
        self.assertEqual(ma.matriculado_por_nombre,'Test Administrador')

    def test_reasignacion_administrativa_tambien_identifica_el_anio_modificado(self):
        with self.como():
            self.ma.curso=self.destino
            self.ma.anio=2027
            self.ma.save(update_fields=['curso','anio'])
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.campos_modificados,['anio','curso'])

    def test_auxiliar_de_retiro_legacy_no_se_presenta_como_matricula_original(self):
        with self.como('movimiento_estudiante', tipo='RETIRO'):
            ma = self.crear()
        self.assertIsNone(ma.registrada_en)
        self.assertEqual(ma.matriculado_por_nombre, '')
        self.assertEqual(ma.origen_registro, '')

    def test_copia_real_registra_origen_sin_heredar_responsable_del_otro_anio(self):
        response = self.client.post(reverse('api_clone_anio'), {'source_year':2026,'target_year':2027,'auto_create_courses':True}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        ma = MatriculaAnual.objects.get(estudiante=self.est, anio=2027)
        self.assertEqual(ma.origen_registro, 'COPIA')
        self.assertEqual(ma.matriculado_por_nombre, 'Test Administrador')
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.matriculado_por_nombre, '')

    def test_importacion_no_impone_metadatos_y_validacion_no_deja_cambios(self):
        response = self.importar({'matriculas':[{'anio':2026,'rut':self.est.rut,'curso_nivel':'1° Básico','curso_letra':'A','registrada_en':'2020-01-01T00:00:00Z'}]}, datasets=('matriculas',))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(any('administrativ' in str(message) for message in get_messages(response.wsgi_request)))
        self.ma.refresh_from_db()
        self.assertNotEqual(str(self.ma.registrada_en), '2020-01-01T00:00:00Z')
        original = self.ma.modificada_en
        self.importar({'estudiantes':[self.payload(domicilio='No guardar')]}, validate_only='true')
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.domicilio, 'Domicilio original')
        self.assertEqual(self.ma.modificada_en, original)

    def test_no_infiere_datos_antiguos_y_conserva_actor_al_borrar_usuario(self):
        MatriculaAnual.objects.filter(pk=self.ma.pk).update(registrada_en=None)
        response = self.client.get(reverse('detalles_estudiante',args=[self.est.pk]), {'anio':2026})
        self.assertContains(response, 'Datos administrativos')
        self.assertContains(response, 'No registrado')
        self.assertEqual(response.context['ma'].matriculado_por_nombre, '')
        with self.como():
            nueva = self.crear()
        self.admin.delete()
        nueva.refresh_from_db()
        self.assertEqual(nueva.matriculado_por_nombre, 'Test Administrador')
        self.assertEqual(nueva.matriculado_por_rol, 'Administrador')

    def test_transaccion_y_contexto_no_dejan_datos_de_una_operacion_fallida(self):
        original = self.ma.fecha_matricula
        with self.assertRaises(RuntimeError):
            with self.como():
                with transaction.atomic():
                    self.ma.fecha_matricula = date(2026,12,17)
                    self.ma.save(update_fields=['fecha_matricula'])
                    raise RuntimeError('Revertir')
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, original)
        self.assertIsNone(self.ma.modificada_en)
        self.assertIsNone(solicitud_actual.get())


class ObservacionesAdministrativasTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse('observacion_administrativa', args=[self.ma.pk])

    def test_anota_con_autor_rol_fecha_y_escapa_html(self):
        self.assertEqual(self.client.get(self.url).context['anio_view'], self.ma.anio)
        response = self.client.post(self.url, {'texto':'Trámite <script>alert(1)</script>', 'autor_nombre':'Falso'})
        self.assertEqual(response.status_code, 302)
        nota = ObservacionAdministrativa.objects.get()
        self.assertEqual(nota.autor_nombre, 'Test Administrador')
        self.assertEqual(nota.autor_rol, 'Administrador')
        self.assertIsNotNone(nota.registrada_en)
        response = self.client.get(reverse('detalles_estudiante',args=[self.est.pk]), {'anio':2026})
        self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')

    def test_texto_vacio_o_largo_no_se_guarda(self):
        for texto in ['', '   ', 'x'*2001]:
            with self.subTest(texto=texto[:10]):
                self.assertEqual(self.client.post(self.url, {'texto':texto}).status_code, 400)
        self.assertFalse(ObservacionAdministrativa.objects.exists())

    def test_permisos_actual_y_anual_y_matricula_eliminada(self):
        self.client.force_login(self.user)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_view=True)
        self.assertEqual(self.client.post(self.url, {'texto':'No permitido'}).status_code, 403)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_edit=True)
        self.est.curso = self.media
        self.est.save(update_fields=['curso'])
        self.assertEqual(self.client.post(self.url, {'texto':'No permitido'}).status_code, 403)
        self.client.force_login(self.admin)
        MatriculaAnual.objects.filter(pk=self.ma.pk).update(eliminada_en=timezone.now())
        self.assertEqual(self.client.post(self.url, {'texto':'No permitido'}).status_code, 403)
        self.assertFalse(ObservacionAdministrativa.objects.exists())

    def test_csrf_anonimo_y_conservacion_de_notas(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.admin)
        self.assertEqual(csrf.post(self.url, {'texto':'No guardar'}).status_code, 403)
        self.assertEqual(Client().post(self.url, {'texto':'No guardar'}).status_code, 302)
        self.client.post(self.url, {'texto':'Nota conservada'})
        self.admin.delete()
        nota = ObservacionAdministrativa.objects.get()
        self.assertEqual(nota.autor_nombre, 'Test Administrador')
        self.assertEqual(nota.texto, 'Nota conservada')

    def test_rechaza_reasignacion_entre_lectura_inicial_y_bloqueo(self):
        from app.models import Estudiante
        otro=Estudiante.objects.get(pk=self.est.pk)
        otro.pk=None
        otro.rut='987654321'
        otro.curso=self.media
        otro.save()
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_view=True,can_edit=True)
        self.client.force_login(self.user)
        cambiado=False
        def intercalar(qs,*args,**kwargs):
            nonlocal cambiado
            obj=get_object_or_404(qs,*args,**kwargs)
            if qs.model is MatriculaAnual and not cambiado:
                MatriculaAnual.objects.filter(pk=self.ma.pk).update(estudiante=otro)
                cambiado=True
            return obj
        with patch('app.views.historial.get_object_or_404',side_effect=intercalar):
            response=self.client.post(self.url,{'texto':'No adjuntar al otro estudiante'})
        self.assertEqual(response.status_code,403)
        self.assertFalse(ObservacionAdministrativa.objects.exists())
