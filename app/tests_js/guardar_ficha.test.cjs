const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const template = readFileSync(join(__dirname, '../templates/app/ficha_estudiante.html'), 'utf8');
const script = template.slice(template.indexOf('// ----- Mensajes -----'), template.indexOf('// ----- Imprimir (corrige el año usado) -----'));

function ficha(response) {
  let submit;
  const requests = [], messages = [];
  const print = {
    hidden: true, attributes: {},
    classList: { remove() { print.hidden = false; } },
    setAttribute(name, value) { this.attributes[name] = value; },
  };
  const form = { action: '/guardar-estudiante/', addEventListener(type, handler) { submit = handler; } };
  runInNewContext(script, {
    document: {
      getElementById: id => id === 'newStudentForm' ? form : print,
      createElement: () => ({}), body: { appendChild: element => messages.push(element) },
    },
    FormData: class { get() { return '123456785'; } },
    fetch: async (url, options) => { requests.push({ url, options }); return response; },
    setTimeout() {}, console: { error() {} },
  });
  return {
    print, requests, messages,
    async submit() {
      await submit.call(form, { preventDefault() {} });
      await new Promise(setImmediate);
    },
  };
}

test('envía AJAX y confirma el guardado solo con JSON ok:true', async () => {
  const p = ficha({ ok: true, status: 201, redirected: false, json: async () => ({ ok: true, rut: '123456785' }) });
  await p.submit();
  assert.equal(p.requests[0].url, '/guardar-estudiante/');
  assert.equal(p.requests[0].options.headers?.['X-Requested-With'], 'XMLHttpRequest');
  assert.equal(p.messages.length, 1);
  assert.match(p.messages[0].className, /bg-green/);
  assert.equal(p.print.hidden, false);
  assert.equal(p.print.attributes['data-rut'], '123456785');
});

test('muestra el error de validación sin habilitar imprimir', async () => {
  const p = ficha({ ok: false, status: 400, json: async () => ({ ok: false, error: 'El nombre supera los 100 caracteres.' }) });
  await p.submit();
  assert.equal(p.messages[0].textContent, 'El nombre supera los 100 caracteres.');
  assert.match(p.messages[0].className, /bg-red/);
  assert.equal(p.print.hidden, true);
});

test('una redirección seguida de HTTP 200 no confirma el guardado', async () => {
  const p = ficha({ ok: true, status: 200, redirected: true, json: async () => ({ ok: true }) });
  await p.submit();
  assert.match(p.messages[0].className, /bg-red/);
  assert.equal(p.print.hidden, true);
});

test('un HTTP 200 sin confirmación del servidor no se muestra como éxito', async () => {
  const p = ficha({ ok: true, status: 200, json: async () => ({ ok: false, error: 'No se guardaron los cambios.' }) });
  await p.submit();
  assert.equal(p.messages[0].textContent, 'No se guardaron los cambios.');
  assert.match(p.messages[0].className, /bg-red/);
  assert.equal(p.print.hidden, true);
});

test('una respuesta HTML no muestra éxito ni expone su contenido', async () => {
  const p = ficha({ ok: true, status: 200, json: async () => { throw new SyntaxError('<html>Iniciar sesión</html>'); } });
  await p.submit();
  assert.match(p.messages[0].className, /bg-red/);
  assert.doesNotMatch(p.messages[0].textContent, /<html>/);
  assert.equal(p.print.hidden, true);
});
