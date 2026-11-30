const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const source = readFileSync(join(__dirname, '../static/app/js/campus.js'), 'utf8');

// El DOM y fetch son límites del navegador; se ejecuta el manejador real de campus.js.
function panel({ response, confirm = true } = {}) {
  function element() {
    return {
      _text: '', children: [], disabled: false, hidden: false,
      classList: { add() {}, remove() {}, toggle() {} },
      get textContent() { return this._text + this.children.map(child => child.textContent).join(' '); },
      set textContent(value) { this._text = String(value); this.children = []; },
      set innerHTML(value) { throw new Error('El resultado debe usar texto, no HTML del servidor.'); },
      append(...children) { this.children.push(...children); },
      replaceChildren(...children) { this._text = ''; this.children = children; },
      setAttribute() {},
    };
  }
  const fields = {
    source_year: { value: '2026' }, target_year: { value: '2027' },
    only_activos: { checked: true }, promote_courses: { checked: true },
    overwrite: { checked: false }, auto_create_courses: { checked: true },
    placeholder_level: { value: 'Por Asignar' }, graduate_level: { value: 'Egresados' },
    snapshot_name: { value: 'Matrícula 2027' }, csrfmiddlewaretoken: { value: 'csrf-demo' },
  };
  const handlers = {};
  const form = {
    action: '/api/anio/clone/', elements: { namedItem: name => fields[name] },
    addEventListener: (type, handler) => { handlers[type] = handler; },
    reportValidity: () => true,
  };
  const elements = {
    'form-clonar-anio': form, 'btn-clonar-anio': element(),
    'clone-result': element(), spinner: element(), 'btn-text': element(),
  };
  const requests = [];
  const document = {
    getElementById: id => elements[id] || null,
    querySelector: selector => selector === '#form-clonar-anio' ? form : null,
    querySelectorAll: () => [], addEventListener() {}, createElement: element,
    body: element(),
  };
  runInNewContext(source, {
    document, console, confirm: () => confirm,
    fetch: async (url, options) => {
      requests.push({ url, options });
      return response ? response() : {
        ok: true, status: 200, redirected: false,
        json: async () => ({ ok: true, source_year: 2026, target_year: 2027,
          created: 2, updated: 0, skipped: 1, warnings: ['Falta curso de egreso <script>'] }),
      };
    },
  });
  return { fields, requests, elements, submit: () => handlers.submit?.({ preventDefault() {} }) };
}

test('el formulario envía 2026 → 2027 con opciones y CSRF, y muestra el resultado', async () => {
  const p = panel();
  await p.submit();
  assert.equal(p.requests.length, 1, 'El botón no envió la solicitud de clonación.');
  const request = p.requests[0];
  assert.equal(request.url, '/api/anio/clone/');
  assert.equal(request.options.method, 'POST');
  assert.equal(request.options.headers['X-CSRFToken'], 'csrf-demo');
  assert.deepEqual(JSON.parse(request.options.body), {
    source_year: 2026, target_year: 2027, only_activos: true, promote_courses: true,
    overwrite: false, auto_create_courses: true, placeholder_level: 'Por Asignar',
    graduate_level: 'Egresados', snapshot_name: 'Matrícula 2027',
  });
  assert.match(p.elements['clone-result'].textContent, /Creadas: 2/);
  assert.match(p.elements['clone-result'].textContent, /Omitidas: 1/);
  assert.match(p.elements['clone-result'].textContent, /Falta curso de egreso <script>/);
  assert.equal(p.elements['btn-clonar-anio'].disabled, false);
});

test('un error HTML del servidor se muestra y permite volver a intentar', async () => {
  const p = panel({ response: async () => ({
    ok: false, status: 403, redirected: false, json: async () => { throw new SyntaxError('HTML'); },
  }) });
  await p.submit();
  assert.match(p.elements['clone-result'].textContent, /403/);
  assert.equal(p.elements['btn-clonar-anio'].disabled, false);
});

test('bloquea el doble envío mientras está clonando', async () => {
  let finish;
  const p = panel({ response: () => new Promise(resolve => { finish = resolve; }) });
  const pending = p.submit();
  await p.submit();
  assert.equal(p.requests.length, 1);
  assert.equal(p.elements['btn-clonar-anio'].disabled, true);
  finish({ ok: true, status: 200, json: async () => ({ ok: true, created: 1, updated: 0, skipped: 0, warnings: [] }) });
  await pending;
  assert.equal(p.elements['btn-clonar-anio'].disabled, false);
});

test('rechaza origen y destino iguales sin llamar al servidor', async () => {
  const p = panel();
  p.fields.target_year.value = '2026';
  await p.submit();
  assert.equal(p.requests.length, 0);
  assert.match(p.elements['clone-result'].textContent, /distintos/);
});

test('cancelar la sobrescritura conserva las matrículas sin enviar otra solicitud', async () => {
  const p = panel({ confirm: false });
  p.fields.overwrite.checked = true;
  await p.submit();
  assert.equal(p.requests.length, 0);
  assert.equal(p.elements['btn-clonar-anio'].disabled, false);
});

test('una sesión vencida pide volver a ingresar y deja disponible el botón', async () => {
  const p = panel({ response: async () => ({ ok: true, status: 200, redirected: true }) });
  await p.submit();
  assert.match(p.elements['clone-result'].textContent, /sesión/);
  assert.equal(p.elements['btn-clonar-anio'].disabled, false);
});

test('un resultado sin cambios orienta sobre matrículas existentes y cursos faltantes', async () => {
  const p = panel({ response: async () => ({
    ok: true, status: 200, redirected: false,
    json: async () => ({ ok: true, source_year: 2026, target_year: 2027,
      created: 0, updated: 0, skipped: 2, warnings: [] }),
  }) });
  await p.submit();
  assert.match(p.elements['clone-result'].textContent, /Sobrescribir/);
  assert.match(p.elements['clone-result'].textContent, /Crear cursos destino/);
});
