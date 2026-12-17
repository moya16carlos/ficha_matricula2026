from datetime import date
from unittest.mock import patch

from django.test import Client
from django.urls import reverse
from reportlab.platypus import Paragraph

from app.models import Curso, Estudiante, MatriculaAnual, RegistroActividad
from app.test_regresiones import RegresionesBase


class FechaPdfCursoTests(RegresionesBase):
    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse('imprimir_estudiantes_por_curso', args=[self.basica.pk])
        self.fecha = date(2026, 12, 17)

    def nuevo(self, rut, *, curso=None):
        estudiante = Estudiante.objects.get(pk=self.est.pk)
        estudiante.pk = None
        estudiante.rut = rut
        estudiante.nombre_completo = 'Otro estudiante de prueba'
        estudiante.curso = curso or self.basica
        estudiante.save()
        return MatriculaAnual.objects.create(estudiante=estudiante, anio=estudiante.curso.anio, **MatriculaAnual.defaults_desde_estudiante(estudiante))

    def enviar(self, fecha='2026-12-17'):
        return self.client.post(self.url, {'fecha_matricula': fecha})

    def test_preparacion_informa_y_get_nunca_guarda_fecha(self):
        response = self.client.get(self.url, {'preparar': '1', 'fecha_matricula': '2026-12-17'})
        self.assertEqual(response['Content-Type'].split(';')[0], 'text/html')
        self.assertContains(response, 'Guardar fecha y descargar PDF')
        self.assertContains(response, 'name="fecha_matricula"')
        self.assertEqual(response.context['total'], 1)
        self.assertTrue(RegistroActividad.objects.filter(accion='Preparar impresión de curso').exists())
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))
        response = self.client.get(self.url, {'fecha_matricula': '2026-12-17'})
        self.assertEqual(response['Content-Type'], 'application/pdf')
        response.close()
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))

    def test_guarda_en_todos_y_pdf_y_ficha_individual_muestran_fecha(self):
        otra = self.nuevo('876543210')
        textos = []
        def capturar(texto, *args, **kwargs):
            textos.append(str(texto))
            return Paragraph(texto, *args, **kwargs)
        with patch('app.views.impresion_pdf.Paragraph', side_effect=capturar):
            response = self.enviar()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(b''.join(response.streaming_content).startswith(b'%PDF'))
        self.assertEqual(textos.count('17-12-2026'), 2)
        for ma in [self.ma, otra]:
            ma.refresh_from_db()
            ma.estudiante.refresh_from_db()
            self.assertEqual(ma.fecha_matricula, self.fecha)
            self.assertEqual(ma.estudiante.fecha_matricula, self.fecha)
            detail = self.client.get(reverse('detalles_estudiante', args=[ma.estudiante_id]), {'anio': 2026})
            self.assertEqual(detail.context['estudiante'].fecha_matricula, self.fecha)
        textos.clear()
        with patch('app.views.impresion_pdf.Paragraph', side_effect=capturar):
            response = self.client.get(reverse('imprimir_estudiante', args=[self.est.rut]), {'anio': 2026})
        response.close()
        self.assertIn('17-12-2026', textos)
        log = RegistroActividad.objects.get(accion='Fecha de matrícula e impresión')
        self.assertEqual(log.resultado, 'Completado')
        self.assertIn('fecha_matricula', log.campos)
        self.assertIn('2 matrículas', log.objeto)

    def test_no_modifica_otros_cursos_retirados_eliminados_ni_otros_anios(self):
        otro_curso = self.nuevo('876543210', curso=self.media)
        retirada = self.nuevo('876543211')
        MatriculaAnual.objects.filter(pk=retirada.pk).update(estado='Retirado')
        eliminada = self.nuevo('876543212')
        from django.utils import timezone
        MatriculaAnual.objects.filter(pk=eliminada.pk).update(eliminada_en=timezone.now())
        pasado = Curso.objects.create(nivel='1° Básico', letra='A', anio=2025)
        historica = MatriculaAnual.objects.create(estudiante=self.est, anio=2025, curso=pasado, fecha_matricula=date(2025, 3, 1))
        response = self.enviar()
        self.assertEqual(response.status_code, 200)
        response.close()
        for ma in [otro_curso, retirada, eliminada]:
            ma.refresh_from_db()
            self.assertEqual(ma.fecha_matricula, date(2026, 3, 1))
        historica.refresh_from_db()
        self.assertEqual(historica.fecha_matricula, date(2025, 3, 1))

    def test_imprimir_anio_historico_no_cambia_fecha_actual(self):
        actual = Curso.objects.create(nivel='2° Básico', letra='A', anio=2027)
        self.est.curso = actual
        self.est.fecha_matricula = date(2027, 3, 1)
        self.est.save()
        futuro = MatriculaAnual.objects.create(estudiante=self.est, anio=2027, **MatriculaAnual.defaults_desde_estudiante(self.est))
        response = self.enviar()
        self.assertEqual(response.status_code, 200)
        response.close()
        self.est.refresh_from_db()
        futuro.refresh_from_db()
        self.ma.refresh_from_db()
        self.assertEqual(self.est.fecha_matricula, date(2027, 3, 1))
        self.assertEqual(futuro.fecha_matricula, date(2027, 3, 1))
        self.assertEqual(self.ma.fecha_matricula, self.fecha)
        response = self.client.get(reverse('buscar_estudiantes_por_rut'), {'rut': self.est.rut, 'anio': 2026})
        self.assertEqual(response.json()[0]['fecha_matricula'], '2026-12-17')

    def test_legacy_muestra_fecha_anual_sin_congelar_otros_datos(self):
        MatriculaAnual.objects.filter(pk=self.ma.pk).update(datos_congelados=False)
        self.est.curso = Curso.objects.create(nivel='2° Básico', letra='A', anio=2027)
        self.est.save()
        response = self.enviar()
        self.assertEqual(response.status_code, 200)
        response.close()
        self.ma.refresh_from_db()
        self.assertFalse(self.ma.datos_congelados)
        response = self.client.get(reverse('detalles_estudiante', args=[self.est.pk]), {'anio': 2026})
        self.assertEqual(response.context['estudiante'].fecha_matricula, self.fecha)
        self.assertContains(response, 'no conserva antecedentes históricos completos')

    def test_fechas_invalidas_no_generan_pdf_ni_guardan(self):
        for fecha in ['', '2026-02-30', 'no-es-fecha']:
            with self.subTest(fecha=fecha):
                response = self.enviar(fecha)
                self.assertEqual(response.status_code, 400)
                self.assertContains(response, 'fecha_matricula', status_code=400)
                self.ma.refresh_from_db()
                self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))

    def test_fecha_puede_ser_de_diciembre_del_anio_anterior(self):
        response = self.enviar('2025-12-17')
        self.assertEqual(response.status_code, 200)
        response.close()
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2025, 12, 17))

    def test_solo_imprimir_no_permite_guardar_y_editar_sin_imprimir_tampoco(self):
        self.client.force_login(self.user)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_print=True, can_edit=False)
        response = self.client.get(self.url, {'preparar': '1'})
        self.assertNotContains(response, 'name="fecha_matricula"')
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        response.close()
        self.assertEqual(self.enviar().status_code, 403)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_print=False, can_edit=True)
        self.assertEqual(self.enviar().status_code, 403)
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))

    def test_verifica_permisos_de_todos_antes_de_guardar(self):
        otro = self.nuevo('876543210')
        Estudiante.objects.filter(pk=otro.estudiante_id).update(curso=self.media)
        self.user.permisos_nivel.update(can_print=True)
        self.user.permisos_nivel.filter(nivel='BASICA').update(can_edit=True)
        self.client.force_login(self.user)
        self.assertEqual(self.enviar().status_code, 403)
        self.ma.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))

    def test_csrf_y_anonimo_no_guardan(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(self.url, {'fecha_matricula': '2026-12-17'}).status_code, 403)
        self.assertEqual(Client().post(self.url, {'fecha_matricula': '2026-12-17'}).status_code, 302)

    def test_si_falla_pdf_se_revierte_fecha(self):
        with patch('app.views.impresion_pdf.SimpleDocTemplate.build', side_effect=RuntimeError('Error PDF')):
            with self.assertRaises(RuntimeError):
                self.enviar()
        self.ma.refresh_from_db()
        self.est.refresh_from_db()
        self.assertEqual(self.ma.fecha_matricula, date(2026, 3, 1))
        self.assertEqual(self.est.fecha_matricula, date(2026, 3, 1))

    def test_curso_vacio_no_actualiza(self):
        self.url = reverse('imprimir_estudiantes_por_curso', args=[self.media.pk])
        response = self.enviar()
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'No hay estudiantes', status_code=400)
