const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

const script = readFileSync(path.join(__dirname, '../../core/review.html'), 'utf8')
  .split('<script>')[1].split('</script>')[0];
const EXPORTS = ['json', 'csv', 'redact'];
const image = { ok: true, blob: async () => new Blob(['png']) };
const scanned = name => ({
  ok: true,
  json: async () => ({ status: 'success', documentType: 'pan', confidence: 1, documentFields: { name } }),
});
const tick = () => new Promise(resolve => setImmediate(resolve));

// Runs the page script with every request held open until the test settles it.
function page() {
  const calls = [], live = new Set(), elements = new Map();
  let shown = false, urls = 0;
  function element() {
    return {
      value: '', files: [], textContent: '', disabled: false, children: [],
      getContext: () => ({
        clearRect() { shown = false; }, drawImage() { shown = true; },
        beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, fill() {}, stroke() {},
      }),
      replaceChildren() { this.children = []; }, append(...nodes) { this.children.push(...nodes); },
      add() {}, addEventListener() {}, setAttribute() {},
    };
  }
  const $ = id => elements.get(id) || elements.set(id, element()).get(id);
  for (const id of EXPORTS) $(id).disabled = true;
  $('file').files = [new File(['synthetic'], 'sample.png', { type: 'image/png' })];
  vm.runInNewContext(script, {
    document: { getElementById: $, createElement: element },
    FormData, Blob, AbortController, setTimeout, Option: function () {},
    URL: {
      createObjectURL() { const url = `blob:${++urls}`; live.add(url); return url; },
      revokeObjectURL: url => live.delete(url),
    },
    Image: class { set src(_) { setImmediate(() => this.onload()); } },
    fetch(url, options) {
      if (url === '/documents') return Promise.resolve({ ok: false });
      return new Promise((resolve, reject) => {
        calls.push({ url, body: options.body, resolve, reject });
        options.signal.addEventListener('abort', () => reject(options.signal.reason));
      });
    },
  });
  return {
    $, calls, live,
    order: () => calls.map(call => call.url),
    shown: () => shown,
    exportsDisabled: () => EXPORTS.every(id => $(id).disabled),
    async settle(index, response) { calls[index].resolve(response); await tick(); await tick(); },
    async drop(index) { calls[index].reject(new TypeError('fetch failed')); await tick(); await tick(); },
  };
}

test('The document is shown before OCR is requested, and exports wait for OCR', async () => {
  const p = page();
  p.$('country').value = 'IN';
  const done = p.$('scan').onclick();
  p.$('country').value = 'US';
  assert.deepEqual(p.order(), ['/preview']);
  await p.settle(0, image);
  assert.equal(p.shown(), true);
  assert.deepEqual(p.order(), ['/preview', '/scan']);
  assert.equal(p.calls[1].body.get('country'), 'IN', 'options are the ones chosen when Extract was pressed');
  assert.equal(p.exportsDisabled(), true);
  await p.settle(1, scanned('A'));
  await done;
  assert.equal(p.$('fields').children.length, 1);
  assert.equal(p.shown(), true);
  for (const id of EXPORTS) assert.equal(p.$(id).disabled, false);
});

for (const [name, fail] of [
  ['rejected', p => p.settle(0, { ok: false })],
  ['dropped', p => p.drop(0)],
]) {
  test(`A ${name} preview does not prevent or hide the scan`, async () => {
    const p = page();
    const done = p.$('scan').onclick();
    await fail(p);
    assert.deepEqual(p.order(), ['/preview', '/scan']);
    await p.settle(1, scanned('A'));
    await done;
    assert.match(p.$('raw').textContent, /"A"/);
    assert.equal(p.shown(), false);
    assert.equal(p.$('json').disabled, false);
  });
}

test('A failed scan removes the preview', async () => {
  const p = page();
  const done = p.$('scan').onclick();
  await p.settle(0, image);
  assert.equal(p.live.size, 1);
  await p.settle(1, { ok: false, json: async () => ({ error: 'IMAGE_TOO_BLURRY' }) });
  await done;
  assert.equal(p.$('status').textContent, 'IMAGE_TOO_BLURRY');
  assert.equal(p.shown(), false);
  assert.equal(p.live.size, 0);
  assert.equal(p.exportsDisabled(), true);
  assert.equal(p.$('scan').disabled, false);
});

for (const during of ['/preview', '/scan']) {
  test(`A second scan replaces one aborted during ${during}`, async () => {
    const p = page();
    const first = p.$('scan').onclick();
    if (during === '/scan') await p.settle(0, image);
    const before = p.calls.length;
    const second = p.$('scan').onclick();
    await first;
    assert.equal(p.shown(), false);
    assert.equal(p.live.size, 0);
    assert.equal(p.$('scan').disabled, true, 'the newer scan is still running');
    assert.deepEqual(p.order().slice(before), ['/preview'], 'the aborted run sends nothing more');
    await p.settle(before, image);
    await p.settle(before + 1, scanned('B'));
    await second;
    assert.match(p.$('raw').textContent, /"B"/);
    assert.equal(p.live.size, 1);
  });
}

test('Clear during OCR removes the preview and ignores the result', async () => {
  const p = page();
  const done = p.$('scan').onclick();
  await p.settle(0, image);
  p.$('clear').onclick();
  await p.settle(1, scanned('PRIVATE PERSON'));
  await done;
  assert.equal(p.shown(), false);
  assert.equal(p.live.size, 0);
  assert.equal(p.$('raw').textContent, '');
  assert.equal(p.$('status').textContent, 'Document cleared.');
});
