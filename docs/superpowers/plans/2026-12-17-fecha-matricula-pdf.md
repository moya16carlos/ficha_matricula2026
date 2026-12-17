# Fecha de matrícula del PDF — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans para ejecutar en esta sesión.

**Goal:** Elegir, guardar y visualizar la fecha de matrícula de todos los alumnos impresos de un curso.
**Architecture:** POST transaccional en la vista PDF existente; preparación GET y formulario Django. Reutilizar campos anuales, proyección de ficha y auditoría.
**Tech Stack:** Django, ReportLab, plantillas Campus claro.
**Spec:** docs/superpowers/specs/2026-12-17-fecha-matricula-pdf-design.md

## Global Constraints
- Solo curso/año y matrículas incluidas en el PDF; conservar otros años, retirados y eliminados.
- Requiere permisos imprimir y editar; GET nunca modifica.
- Revertir fecha si falla la generación. No producción ni migraciones.

## Review Focus
- Fecha inválida, vacía y fecha válida de diciembre anterior al año escolar.
- Permisos de todos los alumnos comprobados antes de modificar el primero.
- No alterar curso/año actual al imprimir un año histórico o futuro.
- Ficha legacy debe mostrar fecha anual sin fingir una copia completa.
- Curso vacío y fallo del PDF no dejan modificaciones parciales.

## Tarea 1: Operación y presentación
- [x] Escribir pruebas en app/test_fecha_pdf.py y confirmar RED.
- [x] Añadir formulario, preparación y POST con bloqueo/atomicidad; actualizar proyección legacy y auditoría.
- [x] Añadir plantilla de preparación y conectar los dos accesos existentes.
- [x] Confirmar GREEN y suite Django/Node, migraciones y diff.
- [x] Verificar navegador y PDF con datos ficticios; revisión final del alcance.

## Registro de ejecución
- RED inicial: GET devolvía PDF sin preparación y POST ignoraba la fecha; GREEN de las 12 pruebas de la función.
- RED→GREEN adicional: formulario de edición debe recibir la fecha del año elegido, no la del curso actual. Solo se consulta la fecha anual permitida por nivel.
- Preparar la impresión y guardar/imprimir se distinguen en auditoría. No se almacenan valores personales del formulario.
- Verificación final: 139 pruebas Django con SQLite en memoria y 12 JavaScript; migraciones sin divergencias y diff sin errores.
- Navegador local: cursos y niveles → sección A → PDF; fecha 17/12/2026; descarga; ficha muestra Matriculado 17-12-2026. PDF descargado de 4 páginas: fecha correcta en las dos fichas y reglamento/firmas conservados.
- Revisión independiente de permisos, transacción, año y compatibilidad sin bloqueantes. Bloqueos MariaDB no ejecutados en producción.
- Ruling: trabajar en el workspace compartido y aislar en rama codex/fecha-matricula-pdf; no publicar ni desplegar esta función sin solicitud del usuario.
- No se añadieron migraciones, dependencias ni datos reales. Servidor temporal detenido al terminar.
