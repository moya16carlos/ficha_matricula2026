const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const campus = readFileSync(join(__dirname, '../static/app/js/campus.js'), 'utf8');
const start = campus.indexOf('// Fotografía de documentos');
const script = start < 0 ? '' : campus.slice(start, campus.indexOf("document.body.classList.add('campus-enhanced')", start));

function documentForm() {
  const nodes = {};
  function element(extra = {}) {
    return { name: '', value: '', files: [], hidden: true, handlers: {},
      addEventListener(type, callback) { this.handlers[type] = callback; },
      removeAttribute(name) { this[name] = ''; },
      click() { this.opened = (this.opened || 0) + 1; },
      focus() { this.focused = true; }, ...extra };
  }
  for (const name of ['file', 'input', 'button', 'preview', 'image', 'status', 'clear']) {
    nodes[name] = element();
  }
  nodes.file.name = 'archivo'; nodes.file.required = true;
  const urls = [], revoked = [];
  const form = { querySelector(selector) { if (selector === '[name="archivo"]') return nodes.file; return nodes[selector.replace('[data-document-camera-', '').replace(']', '')]; } };
  runInNewContext(script, {
    document: { querySelectorAll() { return [form]; } },
    URL: { createObjectURL(file) { const value = 'blob:' + file.name; urls.push(value); return value; }, revokeObjectURL(value) { revoked.push(value); } },
  });
  return { ...nodes, urls, revoked,
    choosePhoto(name = 'foto.jpg') { nodes.input.files = [{ name, type: 'image/jpeg' }]; nodes.input.handlers.change(); },
  };
}

test('habilita el botón y abre el selector de cámara sin enviar el formulario', () => {
  const f = documentForm();
  assert.equal(f.button.hidden, false);
  f.button.handlers.click();
  assert.equal(f.input.opened, 1);
});

test('la foto se envía como archivo y muestra vista previa con texto seguro', () => {
  const f = documentForm();
  f.file.value = 'informe.pdf';
  f.choosePhoto('<foto>.jpg');
  assert.equal(f.input.name, 'archivo');
  assert.equal(f.file.name, '');
  assert.equal(f.file.required, false);
  assert.equal(f.file.value, '');
  assert.equal(f.preview.hidden, false);
  assert.equal(f.image.src, 'blob:<foto>.jpg');
  assert.match(f.status.textContent, /<foto>.jpg/);
});

test('cancelar la cámara conserva el archivo seleccionado', () => {
  const f = documentForm();
  f.file.value = 'informe.pdf';
  f.input.handlers.change();
  assert.equal(f.file.value, 'informe.pdf');
  assert.equal(f.file.name, 'archivo');
  assert.equal(f.file.required, true);
  assert.equal(f.preview.hidden, true);
});

test('repetir fotografía reemplaza la anterior y libera su vista previa', () => {
  const f = documentForm();
  f.choosePhoto('primera.jpg');
  f.choosePhoto('segunda.jpg');
  assert.deepEqual(f.revoked, ['blob:primera.jpg']);
  assert.equal(f.input.name, 'archivo');
  assert.equal(f.image.src, 'blob:segunda.jpg');
});

test('quitar la foto restaura la carga obligatoria normal y devuelve el foco', () => {
  const f = documentForm();
  f.choosePhoto();
  f.clear.handlers.click();
  assert.equal(f.input.name, '');
  assert.equal(f.input.value, '');
  assert.equal(f.file.name, 'archivo');
  assert.equal(f.file.required, true);
  assert.equal(f.preview.hidden, true);
  assert.equal(f.image.src, '');
  assert.equal(f.button.focused, true);
  assert.deepEqual(f.revoked, ['blob:foto.jpg']);
});

test('seleccionar un archivo reemplaza la fotografía sin borrar el nuevo archivo', () => {
  const f = documentForm();
  f.choosePhoto();
  f.file.files = [{ name: 'nuevo.pdf' }]; f.file.value = 'nuevo.pdf';
  f.file.handlers.change();
  assert.equal(f.file.name, 'archivo');
  assert.equal(f.file.value, 'nuevo.pdf');
  assert.equal(f.input.name, '');
  assert.equal(f.preview.hidden, true);
});

test('si el selector vacía una foto anterior, no queda una vista previa engañosa', () => {
  const f = documentForm();
  f.choosePhoto();
  f.input.files = [];
  f.input.handlers.change();
  assert.equal(f.file.required, true);
  assert.equal(f.file.name, 'archivo');
  assert.equal(f.preview.hidden, true);
});
