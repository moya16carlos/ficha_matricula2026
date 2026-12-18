# Fotografía de documentos — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans para implementar en esta sesión.

**Goal:** Tomar y revisar una foto en Documentos antes de guardarla.
**Architecture:** Input capture y control de selección en campus.js; multipart y backend existentes.
**Tech Stack:** HTML Media Capture, JavaScript nativo, Django, Campus claro.
**Spec:** docs/superpowers/specs/2026-12-17-foto-documentos-design.md

## Global Constraints
- Archivo JPG/PNG, máximo 10 MB, nombre y guardado explícitos.
- Conservar permisos, validaciones y almacenamiento privado existentes.
- Una selección enviada como archivo; no cargas automáticas ni cambios en producción.

## Review Focus
- Cancelar no borra el archivo elegido.
- Quitar o reemplazar restaura validación y elimina selección anterior.
- Nombre del archivo se muestra como texto, sin HTML.
- Captura sin soporte debe permitir selector normal; cámara física no comprobable en escritorio.
- Vista previa y controles no se muestran a quien no puede editar.

## Tarea única
- [x] Pruebas Node del selector/cancelación/reemplazo y Django de interfaz/carga JPG; confirmar RED.
- [x] Plantilla, interacción y estilo; confirmar GREEN.
- [x] Suite y diff, navegador con foto ficticia y revisión independiente.

## Registro de ejecución
- RED→GREEN de 7 pruebas Node de selección, cancelación, cambio, descarte y texto seguro.
- 140 pruebas Django y 19 Node pasaron; diff sin errores. Backend de validación/almacenamiento y esquema sin modificaciones.
- Navegador local con SQLite y foto ficticia: botón, vista previa, pantalla de 375×812, multipart y guardado confirmado con nombre, fecha y responsable. Viewport restaurado.
- Revisión independiente sin bloqueantes. No se ha probado una cámara física ni compatibilidad HEIC; la captura depende del navegador/dispositivo.
- Ruling: conservar input nativo separado, con un solo name=archivo activo; evita asignar FileList y conserva la validación del servidor.
- Rama local codex/fotos-documentos; no publicar ni desplegar sin solicitud del usuario.
