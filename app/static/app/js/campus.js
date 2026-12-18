'use strict';
(() => {
  const title = document.querySelector('.campus-content h1');
  const crumb = document.querySelector('.campus-current-page');
  if (title && crumb) crumb.textContent = title.textContent.trim();
  document.querySelectorAll('.campus-mobile-nav a').forEach(link => {
    if (link.pathname === location.pathname) link.setAttribute('aria-current', 'page');
  });

  const sidebar = document.getElementById('campus-navigation');
  const scrim = document.querySelector('[data-campus-close]');
  const menuButtons = [...document.querySelectorAll('[data-campus-menu]')];
  let menuOpener;
  function closeMenu() {
    sidebar?.classList.remove('is-open');
    scrim?.classList.remove('is-open');
    if (scrim) scrim.hidden = true;
    menuButtons.forEach(button => button.setAttribute('aria-expanded', 'false'));
    document.body.style.overflow = '';
    menuOpener?.focus();
  }
  menuButtons.forEach(button => button.addEventListener('click', () => {
    if (sidebar.classList.contains('is-open')) return closeMenu();
    menuOpener = button;
    sidebar.classList.add('is-open');
    scrim.hidden = false;
    scrim.classList.add('is-open');
    menuButtons.forEach(item => item.setAttribute('aria-expanded', 'true'));
    document.body.style.overflow = 'hidden';
    sidebar.querySelector('a').focus();
  }));
  scrim?.addEventListener('click', closeMenu);
  document.addEventListener('keydown', event => {
    if (!sidebar?.classList.contains('is-open')) return;
    if (event.key === 'Escape') closeMenu();
    if (event.key === 'Tab') {
      const links = [...sidebar.querySelectorAll('a[href], button:not([disabled])')];
      const first = links[0], last = links[links.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });

  // Associate the existing field labels without changing IDs used by the AJAX forms.
  document.querySelectorAll('label:not([for])').forEach((label, i) => {
    if (label.querySelector('input,select,textarea')) return;
    const control = label.parentElement.querySelector('input:not([type=hidden]),select,textarea');
    if (!control) return;
    if (!control.id) control.id = 'campus-control-' + i;
    label.htmlFor = control.id;
  });

  document.querySelectorAll('.campus-content table').forEach(table => {
    if (!table.closest('.overflow-x-auto,.overflow-auto,.campus-table-wrap')) {
      const wrapper = document.createElement('div'); wrapper.className = 'campus-table-wrap';
      table.before(wrapper); wrapper.append(table);
    }
    if (['listar_estudiantes','listar_estudiantes_anio','listar_estudiantes_anio_var','listar_usuarios','listar_estudiantes_admin','registro_actividad'].includes(document.body.dataset.page)) {
      table.dataset.campusCards = '';
      const labels = [...table.querySelectorAll('thead th')].map(th => th.textContent.trim());
      table.querySelectorAll('tbody tr').forEach(row => [...row.cells].forEach((cell, i) => {
        if (!cell.hasAttribute('colspan') && labels[i]) cell.dataset.label = labels[i];
      }));
    }
  });

  function makeButton(text, className) {
    const button = document.createElement('button'); button.type = 'button';
    button.className = className; button.textContent = text; return button;
  }
  const coursePicker = document.querySelector('[data-campus-course-picker]');
  coursePicker?.addEventListener('change', event => {
    if (event.target.name === 'anio') coursePicker.elements.nivel.value = '';
    if (event.target.name !== 'curso') coursePicker.elements.curso.value = '';
    coursePicker.requestSubmit();
  });
  const cloneForm = document.getElementById('form-clonar-anio');
  if (cloneForm) {
    const button = document.getElementById('btn-clonar-anio');
    const result = document.getElementById('clone-result');
    const spinner = document.getElementById('spinner');
    const label = document.getElementById('btn-text');
    function showCloneResult(message, type, warnings = []) {
      result.classList.remove('hidden');
      result.setAttribute('role', type === 'error' ? 'alert' : 'status');
      result.classList.add('campus-message');
      for (const name of ['error', 'success', 'warning']) result.classList.toggle(name, name === type);
      result.textContent = message;
      warnings.forEach(warning => {
        const paragraph = document.createElement('p');
        paragraph.textContent = warning;
        result.append(paragraph);
      });
    }
    cloneForm.addEventListener('submit', async event => {
      event.preventDefault();
      if (button.disabled || !cloneForm.reportValidity()) return;
      const field = name => cloneForm.elements.namedItem(name);
      const source = Number(field('source_year').value);
      const target = Number(field('target_year').value);
      if (source === target) {
        showCloneResult('El año origen y el destino deben ser distintos.', 'error');
        return;
      }
      if (field('overwrite').checked && !confirm(`¿Sobrescribir las matrículas que ya existen en ${target} con los datos de ${source}?`)) return;
      const payload = { source_year: source, target_year: target };
      for (const name of ['only_activos', 'promote_courses', 'overwrite', 'auto_create_courses']) payload[name] = field(name).checked;
      for (const name of ['snapshot_name', 'placeholder_level', 'graduate_level']) payload[name] = field(name).value.trim() || null;
      button.disabled = true;
      spinner.classList.remove('hidden');
      label.textContent = 'Clonando…';
      showCloneResult(`Clonando ${source} → ${target}…`, 'warning');
      try {
        const response = await fetch(cloneForm.action, {
          method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': field('csrfmiddlewaretoken').value },
          body: JSON.stringify(payload),
        });
        if (response.redirected) throw new Error('La sesión venció o no tienes permiso. Inicia sesión como administrador y vuelve a intentarlo.');
        const data = await response.json().catch(() => null);
        if (!response.ok || !data || data.ok !== true) {
          throw new Error(data?.error || `No se pudo clonar (HTTP ${response.status}). Recarga la página; si persiste, revisa el registro del servidor.`);
        }
        const total = data.created + data.updated;
        showCloneResult(`${source} → ${target}. Creadas: ${data.created}. Actualizadas: ${data.updated}. Omitidas: ${data.skipped}.`, total ? 'success' : 'warning', data.warnings || []);
        if (!total) {
          const help = document.createElement('p');
          help.textContent = 'Sin cambios: comprueba las matrículas del año origen y los filtros. Si ya existen en destino, se conservan salvo que actives «Sobrescribir si ya existen». Si faltan cursos, activa «Crear cursos destino que falten» en Opciones avanzadas.';
          result.append(help);
        }
      } catch (error) {
        showCloneResult(error.message || 'No se pudo conectar con el servidor. Vuelve a intentarlo.', 'error');
      } finally {
        button.disabled = false;
        spinner.classList.add('hidden');
        label.textContent = 'Clonar año';
      }
    });
  }
  document.querySelectorAll('form[data-campus-wizard]').forEach(form => {
    form.querySelectorAll('[required]').forEach(control => {
      const label = control.labels?.[0];
      if (label && !label.textContent.includes('*')) {
        const marker = document.createElement('span');
        marker.textContent = ' *'; marker.className = 'text-red-600'; label.append(marker);
      }
    });
    const panels = [...form.children].filter(el => el.matches('section,div') && el.querySelector('input:not([type=hidden]),select,textarea'));
    if (panels.length < 2) return;
    if (panels.length === 5) {
      const review = document.createElement('section'); review.className = 'campus-card campus-card-pad';
      const heading = document.createElement('h2'); heading.textContent = 'Revisar y finalizar';
      review.append(heading); panels.at(-1).after(review); panels.push(review);
    }
    const labels = ['Estudiante','Padres','Apoderado titular','Apoderado suplente','Salud y antecedentes','Revisar y finalizar'];
    const actions = new Set();
    form.querySelectorAll('button[type=submit]').forEach(button => {
      let parent = button;
      while (parent.parentElement !== form) parent = parent.parentElement;
      actions.add(parent); parent.classList.add('campus-wizard-actions');
    });
    const wrapper = document.createElement('div'); wrapper.className = 'campus-wizard-layout';
    const nav = document.createElement('nav'); nav.className = 'campus-steps'; nav.setAttribute('aria-label', 'Pasos de la matrícula');
    form.before(wrapper); wrapper.append(nav, form);
    const bar = document.createElement('div'); bar.className = 'campus-wizard-bar'; bar.setAttribute('aria-hidden', 'true');
    const progress = document.createElement('div'); bar.append(progress); form.prepend(bar);
    const status = document.createElement('p'); status.className = 'campus-wizard-status text-sm text-slate-600'; status.setAttribute('role','status');
    const controls = document.createElement('div'); controls.className = 'campus-wizard-controls';
    const previous = makeButton('← Anterior','campus-btn');
    const count = document.createElement('span');
    const next = makeButton('Continuar →','campus-btn primary');
    controls.append(previous, count, next); form.append(status, controls);
    const summary = document.createElement('div'); summary.className = 'campus-review'; panels.at(-1).append(summary);
    let current = 0;
    const buttons = panels.map((panel, i) => {
      panel.dataset.campusStep = String(i);
      const button = makeButton('', 'campus-step-button');
      const number = document.createElement('span'); number.className = 'campus-step-number'; number.textContent = i + 1;
      const label = document.createElement('span'); label.textContent = labels[i];
      button.append(number,label); button.setAttribute('aria-label', `Paso ${i+1}: ${labels[i]}`);
      button.addEventListener('click', () => show(i, true)); nav.append(button); return button;
    });
    const help = document.createElement('p'); help.className = 'campus-step-help';
    help.textContent = 'Completa un bloque a la vez. Puedes volver para revisar los antecedentes antes de guardarlos.'; nav.append(help);
    function review() {
      summary.replaceChildren();
      const heading = document.createElement('h3'); heading.textContent = 'Un último vistazo antes de guardar';
      const list = document.createElement('dl');
      for (const [label,name] of [['Estudiante','nombre_completo'],['RUT','rut'],['Curso','curso'],['Curso','curso_id'],['Apoderado titular','nombre_apoderado'],['Teléfono de contacto','telefono_apoderado'],['Fecha de matrícula','fecha_matricula']]) {
        const field = form.elements.namedItem(name); if (!field) continue;
        const group = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
        dt.textContent = label; dd.textContent = field.tagName === 'SELECT' ? field.selectedOptions[0]?.textContent || 'Sin seleccionar' : field.value || 'Sin completar';
        group.append(dt, dd); list.append(group);
      }
      summary.append(heading,list);
    }
    form.addEventListener('input', () => { if (current === panels.length - 1) review(); });
    form.addEventListener('change', () => { if (current === panels.length - 1) review(); });
    function show(index, focus=false) {
      current = index; status.textContent = '';
      panels.forEach((panel,i) => panel.hidden = i !== current);
      buttons.forEach((button,i) => { if(i === current) button.setAttribute('aria-current','step'); else button.removeAttribute('aria-current'); });
      actions.forEach(action => action.hidden = current !== panels.length - 1);
      previous.disabled = current === 0; next.hidden = current === panels.length - 1;
      count.textContent = `Paso ${current+1} de ${panels.length}`;
      progress.style.width = `${(current+1)/panels.length*100}%`;
      const oldCount = document.getElementById('bar-seccion'); if(oldCount) oldCount.textContent = count.textContent;
      if(current === panels.length-1) review();
      if(focus) { const title = panels[current].querySelector('h2') || panels[current]; title.tabIndex = -1; title.focus({preventScroll:true}); panels[current].scrollIntoView({block:'start',behavior:'auto'}); }
    }
    function invalid(panel) { return [...panel.querySelectorAll('input,select,textarea')].find(field => field.willValidate && !field.checkValidity()); }
    next.addEventListener('click', () => {
      const bad = invalid(panels[current]);
      if(bad) { bad.focus(); bad.reportValidity(); return; }
      if(panels[current].querySelector('.bad')) { status.textContent = 'Revisa los campos marcados antes de continuar.'; return; }
      show(current+1,true);
    });
    previous.addEventListener('click', () => show(current-1,true));
    form.noValidate = true;
    form.addEventListener('submit', event => {
      if (current !== panels.length - 1) {
        event.preventDefault(); event.stopImmediatePropagation(); show(panels.length - 1, true); return;
      }
      const panel = panels.find(panel => invalid(panel));
      if(panel) { event.preventDefault(); event.stopImmediatePropagation(); show(panels.indexOf(panel)); const bad = invalid(panel); bad.focus(); bad.reportValidity(); }
    }, true);
    form.addEventListener('reset', () => show(0));
    form.addEventListener('campus:loaded', () => show(0));
    document.addEventListener('click', event => {
      const anchor = event.target.closest('a[href^="#"]'); if(!anchor) return;
      const target = document.getElementById(anchor.hash.slice(1));
      const panel = target?.closest('[data-campus-step]');
      if(panel && form.contains(panel)) show(panels.indexOf(panel));
    }, true);
    show(0);
  });

  const settings = document.querySelector('[data-campus-settings]');
  if(settings) {
    const groups = [['General',['c06']],['Año y cursos',['c04','c05','c09','c10']],['Documentos y firmas',['c01','c02','c03']],['Accesos',['c07','c08']],['Importar / exportar',['c11','c12']]];
    const nav = document.createElement('nav'); nav.className = 'campus-settings-nav'; nav.setAttribute('aria-label','Secciones de configuración');
    settings.prepend(nav);
    const sections = [...settings.querySelectorAll('section[id^="c"]')];
    let selected = 0;
    function showGroup(index) {
      selected = index;
      sections.forEach(section => section.hidden = !groups[index][1].includes(section.id));
      [...nav.children].forEach((button,i) => button.setAttribute('aria-current',i===index?'page':'false'));
    }
    groups.forEach(([label],i) => {const button=makeButton(label,'');button.addEventListener('click',()=>showGroup(i));nav.append(button);});
    const courseErrors = document.getElementById('errores-curso');
    const requested = groups.findIndex(([,ids]) => ids.includes(courseErrors ? 'c05' : location.hash.slice(1)));
    showGroup(requested >= 0 ? requested : selected);
    courseErrors?.focus();
    const courseForm = document.getElementById('form-crear-curso');
    const messages = document.querySelector('.campus-messages');
    if (courseForm && messages && location.hash === '#c05') courseForm.before(messages);
    settings.querySelectorAll('a[href^="#c"]').forEach(anchor => anchor.addEventListener('click',() => {
      const index = groups.findIndex(([,ids])=>ids.includes(anchor.hash.slice(1)));if(index>=0)showGroup(index);
    }));
  }
  const detail = document.querySelector('[data-campus-detail]');
  if(detail) {
    const panels=[...detail.querySelectorAll('[data-campus-panel]')];
    const groups=[['Resumen',['estudiante']],['Familia y apoderados',['padres','apoderados']],['Salud y antecedentes',['salud','transporte']],['Documentos',['documentos']],['Historial escolar',['historial']],['Identificación',['rut']]];
    const available=groups.filter(([,ids])=>panels.some(panel=>ids.includes(panel.dataset.campusPanel)));
    const nav=document.createElement('nav');nav.className='campus-detail-tabs';nav.setAttribute('aria-label','Secciones de la ficha');detail.before(nav);
    function showGroup(index) {
      panels.forEach(panel=>panel.hidden=!available[index][1].includes(panel.dataset.campusPanel));
      [...nav.children].forEach((button,i)=>button.setAttribute('aria-current',i===index?'page':'false'));
    }
    available.forEach(([label],i)=>{const button=makeButton(label,'');button.addEventListener('click',()=>showGroup(i));nav.append(button);});
    if(available.length)showGroup(0);
    function activateHash(hash) {
      const panel = [...panels].find(panel => '#' + panel.id === hash);
      const index = available.findIndex(([,ids]) => ids.includes(panel?.dataset.campusPanel));
      if (index >= 0) showGroup(index);
    }
    activateHash(location.hash);
    document.querySelectorAll('a[href="#seccion-rut"],a[href="#historial-escolar"]').forEach(anchor=>anchor.addEventListener('click',()=>activateHash(anchor.hash)));
  }

  const directory = document.querySelector('[data-campus-directory]');
  if(directory) {
    const input=directory.querySelector('[data-directory-search]'), role=directory.querySelector('[data-directory-role]');
    const rows=[...directory.querySelectorAll('[data-directory-row]')];
    const normalize=text=>text.normalize('NFD').replace(/[\u0300-\u036f.\-]/g,'').toLowerCase();
    const filter=()=>{let count=0;rows.forEach(row=>{row.hidden=!(normalize(row.dataset.directorySearch).includes(normalize(input.value))&&(!role.value||role.value===row.dataset.directoryRole));if(!row.hidden)count++;});directory.querySelector('[data-directory-count]').textContent=count;directory.querySelector('[data-directory-empty]').hidden=count>0;};
    input.addEventListener('input',filter);role.addEventListener('change',filter);filter();
  }
  document.querySelectorAll('[data-campus-password]').forEach(button=>button.addEventListener('click',()=>{
    const input=document.getElementById(button.dataset.campusPassword);input.type=input.type==='password'?'text':'password';button.setAttribute('aria-label',input.type==='password'?'Mostrar contraseña':'Ocultar contraseña');
  }));
  document.querySelector('[data-campus-normalize-user]')?.addEventListener('submit',event=>{
    const rut=event.target.elements.namedItem('run');rut.value=rut.value.replace(/[^0-9kK]/g,'').toUpperCase();
  });
  // Fotografía de documentos: solo la selección activa se envía como archivo.
  document.querySelectorAll('[data-document-camera-form]').forEach(form => {
    const file = form.querySelector('[name="archivo"]');
    const camera = form.querySelector('[data-document-camera-input]');
    const button = form.querySelector('[data-document-camera-button]');
    const preview = form.querySelector('[data-document-camera-preview]');
    const image = form.querySelector('[data-document-camera-image]');
    const status = form.querySelector('[data-document-camera-status]');
    const clear = form.querySelector('[data-document-camera-clear]');
    const name = file.name, required = file.required;
    let photoUrl;
    function clearPhoto() {
      if (photoUrl) URL.revokeObjectURL(photoUrl);
      photoUrl = undefined;
      camera.value = '';
      camera.removeAttribute('name');
      file.name = name;
      file.required = required;
      preview.hidden = true;
      image.removeAttribute('src');
      status.textContent = '';
    }
    button.addEventListener('click', () => camera.click());
    camera.addEventListener('change', () => {
      const photo = camera.files[0];
      if (!photo) { if (camera.name) clearPhoto(); return; }
      if (photoUrl) URL.revokeObjectURL(photoUrl);
      file.value = '';
      file.removeAttribute('name');
      file.required = false;
      camera.name = name;
      photoUrl = URL.createObjectURL(photo);
      image.src = photoUrl;
      preview.hidden = false;
      status.textContent = 'Foto preparada: ' + photo.name + '. Escribe un nombre y pulsa Guardar documento.';
    });
    file.addEventListener('change', () => { if (file.files.length) clearPhoto(); });
    clear.addEventListener('click', () => { clearPhoto(); button.focus(); });
    button.hidden = false;
  });
  document.body.classList.add('campus-enhanced');
})();
