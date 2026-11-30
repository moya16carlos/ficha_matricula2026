from django.urls import reverse

from app.models import Curso
from app.test_regresiones import RegresionesBase
from app.views.anios import clone_matriculas_anio


class CursosPersonalizadosTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse('panel_config_documentos')

    def crear(self, **changes):
        return self.client.post(self.url, {
            'form_type': 'curso_create', 'nivel': 'Pruebas', 'letra': '', 'anio': 2026, **changes,
        })

    def test_nombre_personalizado_se_valida_tambien_en_el_modelo(self):
        curso = Curso(nivel='Grupo de pruebas de matrícula', anio=2026)
        curso.full_clean()
        curso.save()
        self.assertEqual(Curso.objects.get(pk=curso.pk).nivel, 'Grupo de pruebas de matrícula')

    def test_crear_normaliza_nombre_y_letra_y_regresa_a_cursos(self):
        response = self.crear(nivel='  Grupo   de pruebas  ', letra=' b ')
        self.assertRedirects(response, self.url + '#c05', fetch_redirect_response=False)
        self.assertTrue(Curso.objects.filter(nivel='Grupo de pruebas', letra='B', anio=2026).exists())

    def test_errores_conservan_datos_y_no_crean_cursos(self):
        for cambios, campo in (({'nivel': ' '}, 'nivel'), ({'nivel': 'x' * 101}, 'nivel'),
                               ({'letra': 'ABC'}, 'letra'), ({'anio': '-1'}, 'anio'),
                               ({'anio': 'no es un año'}, 'anio')):
            with self.subTest(cambios=cambios):
                before = Curso.objects.count()
                response = self.crear(**cambios)
                self.assertEqual(response.status_code, 200)
                self.assertIn(campo, response.context['form_curso'].errors)
                self.assertEqual(response.context['form_curso']['nivel'].value(), cambios.get('nivel', 'Pruebas'))
                self.assertEqual(Curso.objects.count(), before)

    def test_repetir_nombre_sin_letra_no_duplica_aunque_cambie_mayusculas(self):
        Curso.objects.create(nivel='Pruebas', letra='', anio=2026)
        self.crear(nivel=' pruebas ')
        self.assertEqual(Curso.objects.filter(nivel__iexact='pruebas', anio=2026).count(), 1)

    def test_grupo_sin_letra_abre_su_nomina_al_seleccionarlo(self):
        curso = Curso.objects.create(nivel='Pruebas', anio=2026)
        self.ma.curso = curso
        self.ma.save(update_fields=['curso'])
        response = self.client.get(reverse('listar_estudiantes_admin'), {'anio': 2026, 'nivel': 'Pruebas'})
        self.assertEqual(response.context['curso_seleccionado'], curso)
        self.assertEqual([e.id for e in response.context['estudiantes']], [self.est.pk])

    def test_grupo_personalizado_respeta_permisos_de_ambos_niveles(self):
        curso = Curso.objects.create(nivel='Pruebas', anio=2026)
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.client.force_login(self.user)
        url = reverse('listar_estudiantes_admin')
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_view=True)
        response = self.client.get(url, {'anio': 2026, 'nivel': 'Pruebas'})
        self.assertNotIn('Pruebas', response.context['niveles'])
        self.user.permisos_nivel.filter(nivel='MEDIA').update(can_view=True)
        response = self.client.get(url, {'anio': 2026, 'nivel': 'Pruebas'})
        self.assertEqual(response.context['curso_seleccionado'], curso)

    def test_importar_cursos_personalizados_y_rechazar_nombres_excesivos(self):
        self.importar({'cursos': [{'nivel': 'Retirado', 'letra': '', 'anio': 2026}]}, datasets=('cursos',))
        self.assertTrue(Curso.objects.filter(nivel='Retirado', anio=2026).exists())
        before = Curso.objects.count()
        self.importar({'cursos': [{'nivel': 'x' * 101, 'anio': 2026}]}, datasets=('cursos',))
        self.assertEqual(Curso.objects.count(), before)

    def test_crear_grupo_retirado_no_cambia_el_estado_del_estudiante(self):
        self.crear(nivel='Retirado')
        self.est.refresh_from_db()
        self.assertEqual(self.est.estado, 'Activo')
        self.assertEqual(self.est.curso, self.basica)

    def test_usuario_sin_rol_admin_no_puede_crear(self):
        self.client.force_login(self.user)
        self.crear()
        self.assertFalse(Curso.objects.filter(nivel='Pruebas').exists())

    def test_ningun_nombre_de_grupo_concede_acceso_sin_permisos(self):
        curso = Curso.objects.create(nivel='__NO_PERM__', anio=2026)
        self.ma.curso = curso
        self.ma.save(update_fields=['curso'])
        self.user.is_staff = True
        self.user.save(update_fields=['is_staff'])
        self.client.force_login(self.user)
        response = self.client.get(reverse('listar_estudiantes_admin'), {
            'anio': 2026, 'nivel': '__NO_PERM__', 'curso': curso.pk,
        })
        self.assertEqual(response.context['niveles'], [])
        self.assertEqual(response.context['estudiantes'], [])

    def test_nombre_inactivos_no_se_confunde_con_el_filtro_de_estado(self):
        curso = Curso.objects.create(nivel='inactivos', anio=2026)
        self.ma.curso = curso
        self.ma.save(update_fields=['curso'])
        url = reverse('listar_estudiantes_admin')
        response = self.client.get(url, {'anio': 2026, 'nivel': 'inactivos'})
        self.assertFalse(response.context['inactivos'])
        self.assertEqual([e.id for e in response.context['estudiantes']], [self.est.pk])
        response = self.client.get(url, {'anio': 2026, 'estado': 'inactivos', 'curso': curso.pk})
        self.assertTrue(response.context['inactivos'])
        self.assertIsNone(response.context['curso_seleccionado'])
        self.assertEqual(response.context['estudiantes'], [])

    def test_clonar_no_promueve_grupos_por_palabras_dentro_de_su_nombre(self):
        for nombre in ('Pruebas Básico', 'Pruebas Medio', 'Pruebas 1 Básico', 'Grupo 2 Medio'):
            with self.subTest(nombre=nombre):
                curso = Curso.objects.create(nivel=nombre, anio=2026)
                self.ma.curso = curso
                self.ma.save(update_fields=['curso'])
                result = clone_matriculas_anio(2026, 2027, promote_courses=True, auto_create_courses=True)
                self.assertEqual(result['created'], 0)
                self.assertEqual(result['skipped'], 1)
                self.assertTrue(result['warnings'])
        result = clone_matriculas_anio(2026, 2027, promote_courses=False, auto_create_courses=True)
        self.assertEqual(result['created'], 1)
        self.assertTrue(Curso.objects.filter(nivel='Grupo 2 Medio', anio=2027).exists())

    def test_pdf_del_grupo_y_ficha_aceptan_simbolos_en_el_nombre(self):
        curso = Curso.objects.create(nivel='Pruebas <b> & matrícula', anio=2026)
        self.ma.curso = curso
        self.ma.save(update_fields=['curso'])
        self.est.curso = curso
        self.est.save(update_fields=['curso'])
        for name, args in (('imprimir_estudiantes_por_curso', [curso.pk]),
                           ('imprimir_estudiante', [self.est.rut])):
            with self.subTest(name=name):
                response = self.client.get(reverse(name, args=args), {'anio': 2026})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(b''.join(response.streaming_content).startswith(b'%PDF'))
