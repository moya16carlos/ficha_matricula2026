"""Gestión de usuarios del sistema, roles y permisos."""
from ._common import *  # noqa: F401,F403
from app.forms import CrearUsuarioForm


@role_required(ADMIN)
@transaction.atomic
def crear_usuario_view(request):
    """
    - El PRIMER usuario con rol ADMINISTRADOR que se cree se eleva a superusuario automáticamente.
    - Solo un is_superuser puede marcar 'make_superadmin' para elevar a superusuario a otros.
    """
    # Extra: por seguridad, solo staff o ADMIN/DIRECTIVO pueden entrar (mantiene tu lógica original)
    if not (request.user.is_staff or getattr(request.user, 'rol', None) in [ADMIN, DIRECTIVO]):
        messages.error(request, "No tienes permiso para crear usuarios.")
        return redirect("home")

    # Contexto común para GET y para re-render en errores
    ctx = {
        "roles": [ADMIN, DIRECTIVO, PROFESOR, ASISTENTE],
        "can_make_superadmin": bool(getattr(request.user, "is_superuser", False)),
        "form": CrearUsuarioForm(request.POST if request.method == 'POST' else None),
    }

    if request.method == "POST":
        form = ctx['form']
        if not form.is_valid():
            return render(request, 'app/crear_usuario.html', ctx)
        rol = form.cleaned_data['rol']

        make_superadmin_flag = str(request.POST.get('make_superadmin', '')).lower() in ('1', 'true', 'on', 'yes')

        # Reglas de superadmin
        is_first_admin = (rol == ADMIN and not Usuarios.objects.filter(rol=ADMIN).exists())
        wants_superadmin = make_superadmin_flag

        make_superuser = False
        reason_msg = None

        if is_first_admin:
            make_superuser = True
            reason_msg = "Se elevó a superusuario por ser el primer ADMINISTRADOR del sistema."
        elif wants_superadmin:
            if request.user.is_superuser:
                make_superuser = True
                reason_msg = "Se elevó a superusuario por autorización de un Super Admin."
            else:
                messages.warning(request, "No tienes privilegios para otorgar superadmin; se creará sin superpermisos.")

        try:
            usuario = form.save(commit=False)
            usuario.set_password(form.cleaned_data['password'])
            usuario.ofrecer_cambio_clave = True

            # Staff según rol
            if rol in (ADMIN, DIRECTIVO):
                usuario.is_staff = True

            # Superusuario si corresponde
            if make_superuser:
                usuario.is_superuser = True
                usuario.is_staff = True  # coherencia con Django Admin

            with transaction.atomic():
                usuario.save()

            messages.success(request, "Usuario creado exitosamente.")
            if reason_msg:
                messages.info(request, reason_msg)
            try:
                return redirect("listar_usuarios")
            except Exception:
                return redirect("home")

        except IntegrityError:
            form.add_error(None, 'Ya existe un usuario con ese RUT o correo. Revisa los datos.')
            return render(request, "app/crear_usuario.html", ctx)

    # GET
    return render(request, "app/crear_usuario.html", ctx)


@role_required(ADMIN, DIRECTIVO)
def listar_usuarios_view(request):
    # Solo el administrador puede ver la lista completa de usuarios
    if not request.user.is_staff and request.user.rol not in ['ADMINISTRADOR', 'DIRECTIVO']:
        messages.error(request, "No tienes permiso para crear usuarios.")
        return redirect("home")
    
    usuarios = Usuarios.objects.all()
    return render(request, "app/listar_usuarios.html", {"usuarios": usuarios})

@role_required(ADMIN)
def editar_usuario(request, usuario_id):
    # Obtener el usuario a editar
    usuario = get_object_or_404(Usuarios, id_usuario=usuario_id)
    
    if request.method == "POST":
        # Usar valores por defecto vacíos para evitar errores de None
        nombre = request.POST.get('nombre', '').strip()
        apellido = request.POST.get('apellido', '').strip()
        email = request.POST.get('email', '').strip()
        rol = request.POST.get('rol', '').strip()
        password =request.POST.get('password', '')

        if nombre:
            usuario.nombre = nombre
        if apellido:
            usuario.apellido = apellido
        if email:
            usuario.email = email
        if rol:
            usuario.rol = rol
        if password:
            # SEGURIDAD: hashear la contraseña (antes se guardaba texto plano)
            usuario.set_password(password)

        # Guardar cambios en el usuario
        usuario.save()
        return redirect("perfil_usuario", usuario_id=usuario.id_usuario)
    
    # Retornar a la vista de perfil
    return render(request, "app/perfil_usuario.html", {"usuario": usuario})

@role_required(ADMIN)
def perfil_usuario_view(request, usuario_id):
    # Obtener el usuario por ID
    usuario = get_object_or_404(Usuarios, id_usuario=usuario_id)

    # Actualizar foto de perfil si se envía
    if request.method == "POST" and 'foto_perfil' in request.FILES:
        usuario.foto_perfil = request.FILES['foto_perfil']
        usuario.save()
        messages.success(request, "Foto de perfil actualizada exitosamente.")
        return redirect('perfil_usuario', usuario_id=usuario.id_usuario)
    
    # Actualizar información del usuario
    if request.method == "POST":
        nombre = request.POST.get('nombre', '').strip()
        apellido = request.POST.get('apellido', '').strip()
        email = request.POST.get('email', '').strip()
        rol = request.POST.get('rol', '').strip()
        password = request.POST.get('password', '').strip()

        if nombre:
            usuario.nombre = nombre
        if apellido:
            usuario.apellido = apellido
        if email:
            usuario.email = email
        if rol:
            usuario.rol = rol
        if password:
            usuario.set_password(password)
        
        usuario.save()
        messages.success(request, "Información del usuario actualizada exitosamente.")
        return redirect('listar_usuarios')  # fix: antes redirigía a una ruta inválida
    
    return render(request, "app/perfil_usuario.html", {"usuario": usuario})

@role_required(*PERMITIDOS_TODOS)
def listar_estudiantes_admin_view(request):
    if not request.user.is_staff and request.user.rol not in (ADMIN, DIRECTIVO):
        messages.error(request, "No tienes permiso para consultar Cursos y niveles.")
        return redirect("home")

    cursos_permitidos = Curso.objects.filter(
        filtro_q_por_niveles_permitidos(request.user, 'nivel')
    )
    anios = list(AcademicYear.objects.filter(is_visible=True)
                 .order_by('-anio').values_list('anio', flat=True))
    if not AcademicYear.objects.exists():
        anios = list(cursos_permitidos.order_by('-anio').values_list('anio', flat=True).distinct())
    anio = _pick_int(request.GET.get('anio'))
    if anio not in anios:
        anio = anios[0] if anios else None

    cursos = list(cursos_permitidos.filter(anio=anio).order_by('nivel', 'letra'))
    disponibles = {c.nivel for c in cursos}
    niveles = [nivel for nivel, _ in Curso.NIVEL_CHOICES if nivel in disponibles]
    niveles += sorted(disponibles - set(niveles))
    nivel = (request.GET.get('nivel') or '').strip()
    inactivos = request.GET.get('estado') == 'inactivos' or (nivel == 'inactivos' and nivel not in niveles)
    curso_id = _pick_int(request.GET.get('curso'))
    curso = next((c for c in cursos if c.pk == curso_id), None) if not inactivos else None
    if curso and not nivel:
        nivel = curso.nivel
    if nivel not in niveles or inactivos:
        nivel = ''
    secciones = [c for c in cursos if c.nivel == nivel]
    if curso not in secciones:
        curso = None
    if not curso_id and len(secciones) == 1 and not secciones[0].letra:
        curso = secciones[0]

    estudiantes = []
    if anio and (curso or inactivos):
        matriculas = MatriculaAnual.objects.filter(anio=anio, eliminada_en__isnull=True).filter(
            filtro_q_por_niveles_permitidos(request.user, 'curso__nivel')
        ).select_related('curso', 'estudiante__curso')
        # Una matrícula anual manda sobre el curso actual, incluso si ya cambió de letra.
        base = Estudiante.objects.filter(curso__anio=anio).filter(
            filtro_q_por_niveles_permitidos(request.user, 'curso__nivel')
        ).exclude(matriculas_anuales__anio=anio).select_related('curso')
        if curso:
            matriculas = matriculas.filter(curso=curso)
            base = base.filter(curso=curso)
        else:
            matriculas = matriculas.filter(estado__in=('Inactivo', 'Egresado'))
            base = base.filter(estado__in=('Inactivo', 'Egresado'))
        for ma in matriculas:
            ficha = _estudiante_en_matricula(ma.estudiante, ma)
            estudiantes.append(EstuRow(ficha.pk, ficha.rut, ficha.nombre_completo,
                                       ma.curso, ma.estado or ficha.estado))
        estudiantes.extend(base)
        estudiantes.sort(key=lambda estudiante: estudiante.nombre_completo.casefold())

    return render(request, "app/estudiantes_admin.html", {
        'anio': anio, 'anios': anios, 'niveles': niveles, 'nivel': nivel,
        'secciones': secciones, 'curso_seleccionado': curso,
        'estudiantes': estudiantes, 'inactivos': inactivos,
    })

@require_POST
@role_required('ADMINISTRADOR')
def actualizar_rol_usuario(request):
    user_id = request.POST.get('user_id')
    rol = request.POST.get('rol')

    if not user_id or not rol:
        return JsonResponse({'ok': False, 'error': 'Parámetros incompletos.'}, status=400)

    # Validar rol contra las choices del modelo
    valid_roles = dict(Usuarios.ROL_CHOICES).keys()
    if rol not in valid_roles:
        return JsonResponse({'ok': False, 'error': 'Rol inválido.'}, status=400)

    try:
        # pk apunta a id_usuario porque es primary_key=True
        u = Usuarios.objects.get(pk=user_id)
    except Usuarios.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Usuario no existe.'}, status=404)

    u.rol = rol
    u.save(update_fields=['rol'])
    return JsonResponse({'ok': True, 'rol': u.get_rol_display()})

@require_POST
@login_required
@role_required('ADMINISTRADOR')  # seguridad: solo admin puede borrar usuarios
@transaction.atomic
def eliminar_usuario(request):
    def responder(ok, mensaje, status=200):
        if request.POST.get('respuesta_html') == '1':
            (messages.success if ok else messages.error)(request, mensaje)
            return redirect('listar_usuarios')
        return JsonResponse({'ok': True} if ok else {'ok': False, 'error': mensaje}, status=status)

    user_id = _pick_int(request.POST.get('user_id'))
    if not user_id:
        return responder(False, 'ID de usuario inválido.', 400)

    if request.user.id_usuario == int(user_id):
        return responder(False, 'No puedes eliminarte a ti mismo.', 400)

    try:
        usuario = Usuarios.objects.get(pk=user_id)
        if usuario.is_superuser and not request.user.is_superuser:
            return responder(False, 'Solo un Super Admin puede eliminar a otro Super Admin.', 403)
        request.audit_objeto = f'Usuario #{usuario.pk} · {usuario.nombre} {usuario.apellido}'
        usuario.estudiantes_matriculados.filter(Q(quien_matricula__isnull=True) | Q(quien_matricula='')).update(
            quien_matricula=f'{usuario.nombre} {usuario.apellido} ({usuario.get_rol_display()})'
        )
        usuario.delete()
        return responder(True, 'Usuario eliminado. Su actividad anterior se conserva.')
    except Usuarios.DoesNotExist:
        return responder(False, 'Usuario no encontrado.', 404)


@role_required(ADMIN)
@require_GET
def confirmar_eliminar_usuario(request, usuario_id):
    usuario = get_object_or_404(Usuarios, pk=usuario_id)
    if usuario.pk == request.user.pk or (usuario.is_superuser and not request.user.is_superuser):
        raise PermissionDenied('No puedes eliminar esta cuenta.')
    return render(request, 'app/eliminar_usuario.html', {'usuario': usuario})
    
@login_required
@role_required('ADMINISTRADOR')
@require_POST
def cambiar_password_usuario(request):
    user_id = request.POST.get('user_id')
    nueva_password = (request.POST.get('password') or '').strip()

    if not user_id or not nueva_password:
        return JsonResponse({'ok': False, 'error': 'Faltan datos'}, status=400)

    try:
        usuario = Usuarios.objects.get(pk=user_id)
        usuario.password = make_password(nueva_password)
        usuario.save(update_fields=['password'])
        return JsonResponse({'ok': True})
    except Usuarios.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Usuario no encontrado'}, status=404)
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)

def nivel_permission_required(nivel, action):
    """
    nivel: 'BASICA' | 'MEDIA'
    action: 'view' | 'add' | 'edit' | 'print'
    Admin pasa directo. Otros deben tener el permiso específico.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            u = getattr(request, 'user', None)
            if not u or not u.is_authenticated:
                raise PermissionDenied("No autenticado")
            # Admin ve todo
            if getattr(u, 'rol', None) == 'ADMINISTRADOR':
                return view_func(request, *args, **kwargs)
            if not hasattr(u, 'has_nivel_perm') or not u.has_nivel_perm(nivel, action):
                raise PermissionDenied("No autorizado para este nivel/acción")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator

@require_POST
# @csrf_protect
@login_required
def actualizar_permisos_usuario(request):
    """
    Espera:
      user_id: int
      nivel: BASICA | MEDIA
      can_view, can_add, can_edit, can_print: 'true' | 'false'
    Solo ADMINISTRADOR puede actualizar.
    """
    # Solo administradores
    if getattr(request.user, 'rol', None) != 'ADMINISTRADOR':
        return JsonResponse({'ok': False, 'error': 'No autorizado'}, status=403)

    user_id = (request.POST.get('user_id') or '').strip()
    nivel = (request.POST.get('nivel') or '').strip().upper()

    if not user_id or nivel not in ('BASICA', 'MEDIA'):
        return JsonResponse({'ok': False, 'error': 'Datos incompletos o nivel inválido'}, status=400)

    # Parseo de flags booleanos
    flags = {}
    for key in ('can_view', 'can_add', 'can_edit', 'can_print'):
        val = (request.POST.get(key) or '').strip().lower()
        if val not in ('true', 'false'):
            return JsonResponse({'ok': False, 'error': f'Valor inválido para {key}'}, status=400)
        flags[key] = (val == 'true')

    # Cargar modelos
    try:
        usuario = Usuarios.objects.get(pk=user_id)
    except Usuarios.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Usuario no encontrado'}, status=404)

    # Si quieres evitar que un admin se quite a sí mismo todos los permisos de ambos niveles, puedes forzar alguna regla aquí.
    # if usuario == request.user and not any(flags.values()):
    #     return JsonResponse({'ok': False, 'error': 'No puedes quitarte todos los permisos'}, status=400)

    try:
        perm, _ = UsuarioPermiso.objects.get_or_create(usuario=usuario, nivel=nivel)
        perm.can_view  = flags['can_view']
        perm.can_add   = flags['can_add']
        perm.can_edit  = flags['can_edit']
        perm.can_print = flags['can_print']
        perm.save()
        return JsonResponse({'ok': True})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=500)

