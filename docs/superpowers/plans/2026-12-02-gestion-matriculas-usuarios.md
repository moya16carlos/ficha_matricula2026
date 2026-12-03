# Eliminación anual y gestión de usuarios — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans para implementar las tareas en esta sesión.

**Goal:** Eliminar únicamente una matrícula anual conservando antecedentes, habilitar la eliminación de usuarios y su creación con cambio de clave opcional.
**Architecture:** Metadatos de eliminación en MatriculaAnual y un servicio transaccional. Formularios Django y plantillas Campus claro; indicador de oferta de cambio en Usuarios. Reutilizar auditoría y permisos existentes.
**Tech Stack:** Django 5.2, plantillas HTML, JavaScript existente, SQLite para pruebas.
**Spec:** docs/superpowers/specs/2026-12-02-gestion-matriculas-usuarios-design.md

## Global Constraints
- No borrar físicamente estudiantes ni matrículas; no afectar otros años.
- Eliminación solo por administradores, con motivo y auditoría.
- No reactivar o modificar matrículas eliminadas mediante guardados, importaciones o clonación.
- Claves no vacías sin mínimo de longitud ni restricciones de complejidad.
- No modificar producción; conservar la corrección local de guardado.

## Review Focus
- Fallback de fichas antiguas no debe volver a mostrar una matrícula eliminada.
- Un clon o importación no debe reactivar la matrícula eliminada.
- Nombres y auditoría deben sobrevivir a la eliminación del usuario.
- No deben crearse privilegios de superusuario desde formularios manipulados.
- Cambiar la clave propia debe conservar la sesión y no permitir cambiar la de terceros.

## Tarea 1: Matrícula anual eliminada con historial
- [x] Pruebas de eliminación solo del año, preservación de datos, permisos, motivo, legado, listados y copias.
- [x] Ejecutarlas y comprobar fallos antes de implementar.
- [x] Modelos/migración, formulario y servicio transaccional, vista/ruta de confirmación, historial y filtros de consultas.
- [x] Verificar pruebas de matrícula, cursos, retiros, importaciones y PDFs.

## Tarea 2: Creación/eliminación de usuarios y oferta de clave
- [x] Pruebas de creación válida con claves simples, duplicados, roles y privilegios; eliminación con historial; elección de conservar o cambiar y sesión.
- [x] Ejecutarlas y comprobar fallos antes de implementar.
- [x] Modelos/migración, formularios, vistas/rutas y plantillas de creación, eliminación y oferta inicial.
- [x] Verificar que usuarios existentes conservan su acceso habitual y solo la cuenta autenticada cambia su clave.

## Verificación
- [x] Suite Django completa con settings_test y SQLite en memoria, más pruebas Node.
- [x] Migraciones sin divergencias, comprobación del diff y revisión independiente.
- [x] Flujos en navegador local con datos ficticios; nunca crear/eliminar datos reales.

## Registro de ejecución
- 16 pruebas de gestión; 115 Django en total y 12 JavaScript verificadas.
- Se confirmó RED→GREEN de las funciones y de las dos correcciones de revisión.
- Revisión independiente sin bloqueantes después de priorizar el año de la matrícula
  y conservar nombre y rol del matriculador al eliminar su usuario.
- Navegador local: alta con 12345678; confirmaciones; eliminación de 2026 sin perder
  2025; historial con motivo/responsable; oferta inicial; No conserva clave y no
  repite pregunta; formulario adaptable a 375 px.
- No se ejecutó despliegue ni se cambiaron registros de producción.
