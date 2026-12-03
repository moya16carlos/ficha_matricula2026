# Eliminación anual y gestión de usuarios

El usuario solicita eliminar al estudiante solo del año seleccionado, conservando historial; habilitar eliminar y agregar usuarios; permitir cualquier clave inicial no vacía (por ejemplo 12345678); ofrecer al primer ingreso cambiarla o conservarla.

## Enfoque

La matrícula anual se conserva con fecha de eliminación, motivo y nombre del administrador. No se borra la ficha ni se cambia el estado escolar. Borrar físicamente perdería antecedentes; marcar al estudiante completo afectaría otros años. Se usa exclusivamente la eliminación lógica anual.

Solo administradores pueden eliminar matrículas y usuarios. Hay confirmación explícita. Las matrículas eliminadas desaparecen de listados y conteos del año, nóminas PDF y fuentes de clonación, pero siguen consultables en la ficha con su motivo y responsable. Los guardados, importaciones y copias ordinarios no pueden modificarlas o reactivarlas. Se conserva el historial y se registra la acción. Las fichas antiguas sin matrícula reciben una copia anual antes de eliminarla del año.

Eliminar un usuario conserva nombres e historial anteriores. No puede eliminarse la cuenta propia; un administrador sin privilegios de superusuario no elimina un superusuario. La interfaz reutiliza el endpoint de eliminación existente.

Crear usuario valida RUT normalizado, nombres, correo opcional y rol. La clave se cifra y puede ser cualquier texto no vacío, sin mínimo de longitud ni restricciones de complejidad, conforme a lo solicitado. Se conserva la regla existente para otorgar superusuario.

Solo las cuentas creadas a partir de este cambio reciben la oferta de cambio de clave al primer ingreso. Elegir No conserva la clave y cierra la oferta. Elegir Sí permite escribir y confirmar la nueva clave; un error conserva la oferta. El cambio afecta exclusivamente a la cuenta autenticada y conserva la sesión.

Se mantiene la corrección local del falso guardado de la ficha. No se despliega ni se alteran registros reales durante las pruebas.
