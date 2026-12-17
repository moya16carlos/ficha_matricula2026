# Fecha de matrícula al imprimir un curso

Solicitud: elegir una fecha durante la impresión masiva por curso, guardarla para todos los estudiantes impresos y verla en cada ficha.

Se reutiliza la ruta de PDF del curso: GET con preparar=1 muestra curso, año, cantidad y fecha; POST «Guardar fecha y descargar PDF» actualiza y genera el PDF; GET habitual descarga con fechas actuales. Ambos accesos «PDF del curso» abren la preparación.

Solo las matrículas activas (o estado legacy nulo), no eliminadas, del curso y su año. La fecha reemplaza las fechas previas de ese conjunto. Se conserva el resto de los antecedentes. Los usuarios necesitan imprimir y editar tanto el curso seleccionado como los cursos actuales de los estudiantes; quien solo imprime conserva descarga sin modificaciones.

Se actualiza MatriculaAnual.fecha_matricula; Estudiante.fecha_matricula se sincroniza solo si su curso actual pertenece al mismo año. Las fichas legacy sin copia completa también muestran la fecha anual explícita, conservando el aviso de antecedentes incompletos. Fechas anteriores al año escolar son válidas, por ejemplo diciembre de 2026 para matrícula 2027.

Validación Django DateField, CSRF, comprobación completa de permisos antes de escribir, transacción con bloqueo de estudiantes y matrículas. Si falla el PDF se revierte la actualización. Auditoría de responsable, curso/año y nombre del campo, sin datos sensibles. No migración, nuevas dependencias ni cambios en producción.

Alternativas: fecha solo en el PDF incumple la persistencia pedida; actualización separada duplicaría la selección. Se elige guardar y descargar en la misma operación, con descarga sin modificar como alternativa.
