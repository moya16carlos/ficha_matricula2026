# Historial administrativo — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans para implementar en esta sesión.

**Goal:** Mostrar los seis datos administrativos solicitados por matrícula anual y añadir notas con autor/fecha.
**Architecture:** Metadatos en MatriculaAnual y modelo de observaciones. Registro central de diferencias en save mediante contexto de solicitud, integración de auditoría, permisos y presentación Campus claro.
**Tech Stack:** Django 5.2, ContextVar, plantillas, SQLite de pruebas.
**Spec:** docs/superpowers/specs/2026-12-17-historial-administrativo-design.md

## Global Constraints
- No inventar datos de matrículas antiguas ni alterar otros años.
- Nombres/roles conservados al borrar usuarios o cambiar roles; creación inmutable.
- Solo campos anuales efectivamente guardados cuentan como modificación.
- Notas validadas y protegidas por permisos y CSRF; sin editar ni eliminar notas.
- Conservar los cambios de fotografías; no publicar ni desplegar.

## Review Focus
- Guardar lo mismo no cambia última modificación; update_fields no debe registrar valores no guardados.
- Copias/importaciones no heredan ni falsifican metadatos de otra matrícula.
- Contexto no se filtra a otra solicitud ni a tareas fuera de la vista.
- Fallos o validación de importación sin guardar revierten metadatos igual que los datos.
- Matrículas eliminadas y cursos de otros niveles no admiten notas.

## Tarea 1: Persistencia y registro
- [x] Pruebas RED de creación/actualización/orígenes/legacy/protecciones; modelo, helper y migración; GREEN.
- [x] Integrar contexto de solicitud, importación/exportación y admin; comprobar flujos existentes.

## Tarea 2: Notas y vista
- [x] Pruebas RED de permisos, CSRF, conservación y render; modelo/formulario/vista/ruta/plantillas; GREEN.
- [x] Suite completa, migraciones, diff, navegador con datos ficticios y revisión independiente.

## Registro de ejecución
- RED inicial por ausencia del módulo/modelo; GREEN de persistencia y notas. Se comprobaron los cinco orígenes con flujos HTTP reales (incluidos matrícula pública, importación, clonado y reincorporación).
- RED→GREEN de fecha masiva conservando registro original; campos efectivamente guardados; reasignación de año registrada; inmutabilidad y conservación de roles/nombres; rollback y validación sin guardar.
- Revisión independiente detectó una reasignación entre primera lectura y bloqueo de MA. Prueba intercalada RED302→GREEN403 y sin nota; ahora se comprueba identidad del estudiante tras bloquear.
- Navegador con datos ficticios: tarjeta anual2027 con autor original y otro autor en modificación de fecha; agregar nota y confirmar su autor/rol/fecha. Matrículas locales anteriores recibieron metadatos originales vacíos.
- Verificación final: 161 pruebas Django con SQLite en memoria y 19 JavaScript; migraciones sin divergencias y diff limpio.
- Ruling: centralizar en save y contexto acotado a la solicitud para cubrir los guardados existentes; no atribuir creación original a filas legacy auxiliares de retiro/eliminación. Notas append-only por separado y permisos actuales/anuales.
- Pendiente operativo: aplicar migración0037 al desplegar. Sin cambios de producción, commit ni push. Se preservó la función de fotografías pendiente.
