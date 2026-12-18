# Fotografiar documentos desde la ficha

Solicitud: tomar una fotografía desde el celular y guardarla en Documentos del estudiante.

Agregar «Tomar fotografía», con captura nativa de imágenes JPG/PNG y preferencia por cámara trasera. Mostrar vista previa y «Quitar fotografía» antes de guardar. Mantener nombre obligatorio y «Guardar documento»: no subir automáticamente. Cancelar la cámara conserva el archivo anterior; seleccionar otro archivo reemplaza la foto; tomar otra foto reemplaza la anterior.

Reutilizar el campo archivo, validación de contenido y máximo de 10 MB, permisos de edición/consulta, almacenamiento privado, fecha y responsable. Dos selectores locales pero solo el elegido tiene name=archivo al enviar; no copiar FileList ni usar getUserMedia. Sin JavaScript, conservar adjunto normal. El navegador puede abrir un selector si no dispone de captura; no se promete compatibilidad HEIC ni escaneo/OCR.

Alternativas: captura nativa elegida por integrarse al formulario; getUserMedia agregaría permisos y manejo de cámara innecesarios. No modificar backend, datos reales, dependencias ni producción.
