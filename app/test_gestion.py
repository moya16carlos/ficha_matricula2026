from datetime import date

from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from app.models import AcademicYear, Curso, MatriculaAnual, MovimientoEstudiante, RegistroActividad, Usuarios
from app.test_regresiones import RegresionesBase
from app.tests import make_user
from app.views.anios import clone_matriculas_anio, seed_matricula_from_estudiantes


class EliminacionAnualTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)
        self.url = f'/estudiante/{self.est.pk}/eliminar-matricula/'

    def eliminar(self, **changes):
        return self.client.post(self.url, {'anio': 2026, 'motivo': 'Matrícula registrada por error', **changes})

    def test_solo_elimina_del_anio_conservando_datos_y_auditoria(self):
        AcademicYear.objects.create(anio=2027)
        curso = Curso.objects.create(nivel='2° Básico', letra='B', anio=2027)
        siguiente = MatriculaAnual.objects.create(estudiante=self.est, anio=2027,
            **dict(MatriculaAnual.defaults_desde_estudiante(self.est), curso=curso))
        response = self.eliminar()
        self.assertEqual(response.status_code, 302)
        self.ma.refresh_from_db()
        siguiente.refresh_from_db()
        self.est.refresh_from_db()
        self.assertIsNotNone(self.ma.eliminada_en)
        self.assertEqual(self.ma.eliminada_por_nombre, 'Test Administrador')
        self.assertEqual(self.ma.motivo_eliminacion, 'Matrícula registrada por error')
        self.assertIsNone(siguiente.eliminada_en)
        self.assertEqual(self.est.curso, self.basica)
        self.assertEqual(self.ma.domicilio, 'Domicilio original')
        self.assertTrue(RegistroActividad.objects.filter(accion='Eliminar matrícula del año', resultado='Completado').exists())
        response = self.client.get(reverse('detalles_estudiante', args=[self.est.pk]), {'anio': 2026})
        self.assertContains(response, 'Matrícula eliminada del año 2026')
        self.assertContains(response, 'Matrícula registrada por error')
        self.assertNotContains(response, 'Editar ficha')

    def test_no_reaparece_por_fallback_en_listas_y_conteos(self):
        self.eliminar()
        for name, query in (
            ('listar_estudiantes', {'anio': 2026}),
            ('listar_estudiantes', {'anio': 2026, 'curso': self.basica.pk}),
            ('listar_estudiantes_anio', {'anio': 2026}),
            ('listar_estudiantes_admin', {'anio': 2026, 'nivel': '1° Básico', 'curso': self.basica.pk}),
        ):
            with self.subTest(name=name, query=query):
                response = self.client.get(reverse(name), query)
                self.assertNotContains(response, 'Estudiante Básica')
                curso = next(c for c in response.context.get('cursos', []) if c.pk == self.basica.pk) if name != 'listar_estudiantes_admin' else None
                if curso:
                    self.assertEqual(curso.n_est, 0)
        response = self.client.get(reverse('listar_estudiantes_anio'), {'anio': 2026, 'eliminadas': 1})
        self.assertContains(response, 'Estudiante Básica')

    def test_exige_administrador_motivo_y_anio_correcto(self):
        self.assertEqual(self.eliminar(motivo='').status_code, 400)
        self.assertEqual(self.eliminar(anio=2025).status_code, 400)
        self.client.force_login(self.user)
        self.assertEqual(self.eliminar().status_code, 302)
        self.ma.refresh_from_db()
        self.assertIsNone(self.ma.eliminada_en)

    def test_ficha_antigua_sin_matricula_se_conserva_como_eliminada(self):
        self.ma.delete()
        self.assertEqual(self.eliminar().status_code, 302)
        copia = MatriculaAnual.objects.get(estudiante=self.est, anio=2026)
        self.assertIsNotNone(copia.eliminada_en)
        self.assertEqual(copia.nombre_snapshot, 'Estudiante Básica')

    def test_preserva_retiros_previos_y_no_permite_modificar_la_matricula(self):
        response = self.client.post(reverse('movimiento_estudiante', args=[self.est.pk]), {
            'tipo': 'RETIRO', 'anio': 2026, 'fecha': '2026-04-01', 'motivo': 'Traslado',
        })
        self.assertEqual(response.status_code, 302)
        retiro = MovimientoEstudiante.objects.get(estudiante=self.est)
        self.eliminar()
        self.assertTrue(MovimientoEstudiante.objects.filter(pk=retiro.pk, motivo='Traslado').exists())
        self.ma.refresh_from_db()
        self.ma.domicilio = 'Cambio no permitido'
        with self.assertRaises(ValidationError):
            self.ma.save()

    def test_guardado_asignacion_e_importacion_no_reactivan_la_matricula(self):
        self.eliminar()
        for name in ('guardar_estudiante', 'nuevo_estudiante'):
            response = self.client.post(reverse(name), self.payload(nombre_completo='No guardar'), HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertEqual(response.status_code, 400)
        response = self.client.post(reverse('asignar_curso_en_anio'), {
            'rut': self.est.rut, 'anio': 2026, 'curso_id': self.media.pk,
        })
        self.assertEqual(response.status_code, 400)
        self.importar({'estudiantes': [self.payload(nombre_completo='No importar')]})
        self.est.refresh_from_db()
        self.ma.refresh_from_db()
        self.assertEqual(self.est.nombre_completo, 'Estudiante Básica')
        self.assertEqual(self.ma.curso, self.basica)
        self.assertIsNotNone(self.ma.eliminada_en)

    def test_copias_no_reactivan_destino_ni_usan_origen_eliminado(self):
        self.eliminar()
        resultado = seed_matricula_from_estudiantes(2026, overwrite=True)
        self.assertEqual(resultado['actualizados'], 0)
        resultado = clone_matriculas_anio(2026, 2027, auto_create_courses=True)
        self.assertEqual(resultado['created'], 0)
        AcademicYear.objects.get_or_create(anio=2025)
        curso = Curso.objects.create(nivel='1° Básico', letra='A', anio=2025)
        MatriculaAnual.objects.create(estudiante=self.est, anio=2025,
            **dict(MatriculaAnual.defaults_desde_estudiante(self.est), curso=curso))
        resultado = clone_matriculas_anio(2025, 2026, overwrite=True)
        self.assertEqual(resultado['updated'], 0)
        self.ma.refresh_from_db()
        self.assertIsNotNone(self.ma.eliminada_en)

    def test_repetir_no_cambia_el_motivo_ni_la_fecha(self):
        self.eliminar()
        self.ma.refresh_from_db()
        fecha = self.ma.eliminada_en
        self.assertEqual(self.eliminar(motivo='Otro motivo').status_code, 400)
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.eliminada_en, fecha)
        self.assertEqual(self.ma.motivo_eliminacion, 'Matrícula registrada por error')

    def test_movimiento_escolar_no_modifica_una_matricula_eliminada(self):
        self.eliminar()
        response = self.client.post(reverse('movimiento_estudiante', args=[self.est.pk]), {
            'tipo': 'RETIRO', 'anio': 2026, 'fecha': '2026-04-01', 'motivo': 'No aplicar',
        })
        self.assertEqual(response.status_code, 400)
        self.ma.refresh_from_db()
        self.est.refresh_from_db()
        self.assertEqual(self.ma.estado, 'Activo')
        self.assertEqual(self.est.estado, 'Activo')
        self.assertFalse(MovimientoEstudiante.objects.filter(estudiante=self.est).exists())

    def test_responsable_se_conserva_aunque_se_elimine_su_usuario(self):
        self.eliminar()
        otro_admin = make_user('333333333', rol='ADMINISTRADOR')
        self.client.force_login(otro_admin)
        self.client.post(reverse('eliminar_usuario'), {'user_id': self.admin.pk})
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.eliminada_por_nombre, 'Test Administrador')
        self.assertTrue(RegistroActividad.objects.filter(usuario__isnull=True, accion='Eliminar matrícula del año').exists())

    def test_ficha_sin_curso_anual_elimina_el_anio_mostrado(self):
        AcademicYear.objects.create(anio=2025)
        MatriculaAnual.objects.create(estudiante=self.est, anio=2025,
            **dict(MatriculaAnual.defaults_desde_estudiante(self.est), curso=None))
        response = self.client.get(reverse('detalles_estudiante', args=[self.est.pk]), {'anio': 2025})
        self.assertEqual(response.context['anio_view'], 2025)
        self.assertContains(response, self.url + '?anio=2025')
        self.assertNotContains(response, self.url + '?anio=2026')


class GestionUsuariosTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)

    def crear(self, **changes):
        return self.client.post(reverse('crear_usuario'), {
            'run': '12.345.670-K', 'nombre': 'Nueva', 'apellido': 'Persona',
            'email': 'nueva@example.test', 'rol': 'PROFESOR', 'password': '12345678', **changes,
        })

    def test_crea_clave_numerica_y_corta_sin_otorgar_superusuario(self):
        for run, clave in (('12345670K', '12345678'), ('876543214', '1'), ('987654321', ' clave ')):
            response = self.crear(run=run, password=clave, email='', make_superadmin='1')
            self.assertEqual(response.status_code, 302)
            user = Usuarios.objects.get(run=run)
            self.assertTrue(user.check_password(clave))
            self.assertTrue(user.ofrecer_cambio_clave)
            self.assertFalse(user.is_superuser)

    def test_rechaza_vacios_duplicados_y_correo_invalido_conservando_formulario(self):
        for changes in ({'password': ''}, {'run': self.admin.run}, {'email': 'sin-arroba'}, {'rol': 'INVALIDO'}):
            with self.subTest(changes=changes):
                before = Usuarios.objects.count()
                response = self.crear(**changes)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertContains(response, 'Nueva')
                self.assertEqual(Usuarios.objects.count(), before)

    def test_login_ofrece_conservar_la_clave_una_sola_vez(self):
        self.crear()
        usuario = Usuarios.objects.get(run='12345670K')
        self.client.logout()
        response = self.client.post(reverse('login'), {'run': usuario.run, 'password': '12345678'})
        self.assertRedirects(response, '/mi-clave/', fetch_redirect_response=False)
        response = self.client.post('/mi-clave/', {'opcion': 'conservar'})
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)
        usuario.refresh_from_db()
        self.assertFalse(usuario.ofrecer_cambio_clave)
        self.assertTrue(usuario.check_password('12345678'))
        self.client.logout()
        response = self.client.post(reverse('login'), {'run': usuario.run, 'password': '12345678'})
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)

    def test_cambiar_clave_solo_afecta_al_usuario_autenticado_y_conserva_sesion(self):
        self.crear()
        usuario = Usuarios.objects.get(run='12345670K')
        self.client.force_login(usuario)
        response = self.client.post('/mi-clave/', {'opcion': 'cambiar', 'nueva_clave': '1', 'confirmar_clave': 'otra'})
        self.assertEqual(response.status_code, 400)
        usuario.refresh_from_db()
        self.assertTrue(usuario.ofrecer_cambio_clave)
        response = self.client.post('/mi-clave/', {
            'opcion': 'cambiar', 'nueva_clave': '1', 'confirmar_clave': '1', 'user_id': self.admin.pk,
        })
        self.assertEqual(response.status_code, 302)
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password('1'))
        self.assertFalse(usuario.ofrecer_cambio_clave)
        self.assertEqual(int(self.client.session['_auth_user_id']), usuario.pk)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.check_password('1'))
        self.assertTrue(RegistroActividad.objects.filter(usuario=usuario, accion='Elección de clave inicial').exists())

    def test_eliminar_usuario_conserva_historial_y_no_permite_borrarse(self):
        registro = RegistroActividad.objects.create(usuario=self.user, usuario_nombre='Persona anterior',
            accion='Consultar ficha', resultado='Completado', codigo_http=200)
        self.est.matriculado_por = self.user
        self.est.save(update_fields=['matriculado_por'])
        self.assertEqual(self.client.post(reverse('eliminar_usuario'), {'user_id': self.admin.pk}).status_code, 400)
        self.assertEqual(self.client.post(reverse('eliminar_usuario'), {'user_id': 'invalido'}).status_code, 400)
        superadmin = make_user('333333333', rol='ADMINISTRADOR')
        superadmin.is_superuser = True
        superadmin.save(update_fields=['is_superuser'])
        self.assertEqual(self.client.post(reverse('eliminar_usuario'), {'user_id': superadmin.pk}).status_code, 403)
        response = self.client.post(reverse('eliminar_usuario'), {'user_id': self.user.pk})
        self.assertTrue(response.json()['ok'])
        self.assertFalse(Usuarios.objects.filter(pk=self.user.pk).exists())
        registro.refresh_from_db()
        self.est.refresh_from_db()
        self.assertIsNone(registro.usuario_id)
        self.assertEqual(registro.usuario_nombre, 'Persona anterior')
        self.assertIsNone(self.est.matriculado_por_id)
        self.assertEqual(self.est.quien_matricula, 'Test Asistente (Asistente)')
