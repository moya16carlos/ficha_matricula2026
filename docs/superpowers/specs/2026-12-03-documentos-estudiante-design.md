# Documentos por estudiante

Solicitud: habilitar documentos médicos u otros archivos importantes desde la ficha. El usuario confirmó PDF, fotos, Word y Excel; se propuso 10 MB por archivo.

Reutilizar la pestaña Documentos y el modelo y descarga existentes. Nombre obligatorio, archivo obligatorio, fecha automática y nombre del responsable conservado aunque se elimine su usuario. Cada carga agrega un documento; no reemplaza anteriores. Asociación al estudiante, independiente de la matrícula anual.

Formatos iniciales: PDF, JPG/JPEG, PNG, DOCX y XLSX. Validación del servidor de extensión, tamaño y formato básico; no interpretar ni mostrar contenido en línea. Descarga como adjunto, conservando la extensión. No se promete análisis antivirus.

Permisos: consultar y descargar requiere permiso de vista del curso actual; subir requiere edición y consulta de los cursos actual y seleccionado. Sin enlaces públicos. Archivos nuevos en almacenamiento privado con volumen Docker persistente; documentos antiguos continúan leyéndose desde media. Bloquear la ruta pública de documentos antiguos en desarrollo.

Alternativas: reutilizar Documentos (elegida por ajustarse a la ficha existente); módulo separado (duplicaría permisos y navegación); almacenamiento externo (sin necesidad actual). No se añaden borrado, categorías, versiones ni dependencias.

Alcance: modelo/migración, almacenamiento y configuración/volumen/exclusiones, formulario, detalle y descarga, auditoría, pruebas y documentación de respaldo. Sin despliegue ni cambios en producción.
