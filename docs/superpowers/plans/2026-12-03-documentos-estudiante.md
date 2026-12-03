# Documentos por estudiante — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans para implementar en esta sesión.

**Goal:** Subir y descargar documentos privados por estudiante desde la ficha.
**Architecture:** Reutilizar DocumentoEstudiante y el detalle con POST multipart. Almacenamiento privado con lectura compatible de archivos anteriores y volumen persistente; formulario Django y auditoría existentes.
**Tech Stack:** Django 5.2, Pillow instalado, zipfile, plantillas Campus claro.
**Spec:** docs/superpowers/specs/2026-12-03-documentos-estudiante-design.md

## Global Constraints
- PDF, JPG/JPEG, PNG, DOCX y XLSX, hasta 10 MB.
- Preservar documentos anteriores y datos de otros años; no desplegar.
- Descargar con permiso de consulta; subir con permiso de edición.
- No añadir dependencias ni borrar archivos.

## Review Focus
- Extensiones falsificadas, archivos vacíos y Office inválido deben rechazarse.
- Usuarios sin permiso no pueden cargar ni descargar; POST exige CSRF.
- Documentos sobreviven a eliminación anual y del usuario que los subió.
- Nuevos archivos fuera de media; anteriores compatibles y no publicados por Django.
- Fallos de validación muestran error y no anuncian guardado.

## Tarea única: documentos en la ficha
- [x] Escribir app/test_documentos.py: formatos y límites; permisos/CSRF; carga, listado, descarga, legado, preservación e historial.
- [x] Ejecutar con settings_test y confirmar RED.
- [x] Implementar almacenamiento privado, formulario/modelo/migración y ficha, auditoría, configuración de volumen y documentación.
- [x] Confirmar GREEN y suite completa Django/Node, migraciones y diff.
- [x] Revisar interfaz local con datos ficticios.

## Registro de ejecución
- RED inicial: formulario inexistente. GREEN: 12 pruebas de documentos.
- Correcciones de revisión: normalizar media antes de excluir documentos; admitir printerSettings legítimo de Office manteniendo bloqueo de VBA/macros.
- Verificación final: 127 pruebas Django y 12 Node; migraciones sin divergencias, diff sin errores y docker compose config --quiet correcto.
- Navegador con SQLite y datos ficticios: carga y descarga PDF, responsable/fecha y conservación de anteriores; vista 375 × 812 ajustada y restaurada.
- Revisión independiente final de las correcciones sin bloqueantes.
- Ruling: mantener la ficha y cambios previos en este workspace por continuidad de la solicitud; no hacer commit ni desplegar sin una nueva solicitud.
- Pendiente operativo: aplicar migración 0036 y volumen documents_data al desplegar; respaldar BD y ambos volúmenes de archivos. No se incluyó antivirus.
