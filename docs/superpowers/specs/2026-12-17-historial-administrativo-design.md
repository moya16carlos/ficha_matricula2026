# Datos administrativos de la matrícula anual

El usuario aprobó: matriculado por (nombre y rol), fecha de matrícula del año, fecha/hora original de registro, última modificación con responsable y campos, origen (manual/apoderado/importación/copia/reincorporación) y observaciones con autor y fecha.

Una tarjeta en Historial escolar muestra los datos de la matrícula anual consultada; debajo, notas administrativas y movimientos existentes. Las notas se agregan desde un formulario propio, exigen consulta/edición de los cursos actual y anual y no se editan ni eliminan desde la interfaz. Las matrículas eliminadas quedan para consulta.

Se agregan instantáneas de nombre/rol y fechas a MatriculaAnual, conservadas al eliminar usuarios o cambiar sus roles. Las notas tienen matrícula, texto, autor/rol y fecha automáticos. No se reconstruyen responsables ni fechas originales antiguos; la migración deja esos valores vacíos. Cambiar la fecha de matrícula no cambia la fecha original de registro.

La escritura normal de MatriculaAnual registra diferencias de los campos anuales que se guardaron, dentro de su transacción. Contexto de solicitud acotado con ContextVar y reset en finally identifica responsable y origen de las rutas existentes, sin repetir lógica en cada alta/clonado/importación. Los guardados fuera de una solicitud conocen su fecha pero no inventan actor/origen. GET no atribuye autor. Registros auxiliares creados al retirar/eliminar una matrícula legacy no se anuncian como su matrícula original.

Las cargas CSV/JSON no pueden imponer metadatos administrativos, y sus exportaciones ordinarias no incluyen estos campos reservados ni las notas. Los respaldos completos SQL conservan lo almacenado: una restauración SQL no reconstruye información anterior inexistente. No registrar valores personales modificados: solo nombres de campos. Sin dependencias nuevas ni cambios en producción.

Alternativas: inferir desde logs antiguos sería ambiguo; estampar en cada vista duplicaría lógica y omitiría vías. Se elige persistencia anual central con notas separadas.
