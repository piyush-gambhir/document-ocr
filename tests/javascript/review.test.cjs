const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

for (const stage of ['/preview', '/scan']) {
  test(`Clear during ${stage} prevents restoring private document data`, async () => {
    function element() {
      return {
        value: '',
        files: [],
        textContent: '',
        disabled: false,
        getContext: () => ({ clearRect() {} }),
        replaceChildren() {},
        add() {},
        addEventListener() {},
        setAttribute() {},
        append() {},
      };
    }
    const ids = [
      'file',
      'token',
      'country',
      'type',
      'scan',
      'clear',
      'status',
      'canvas',
      'fields',
      'json',
      'csv',
      'redact',
      'raw',
    ];
    const elements = new Map(ids.map((id) => [id, element()]));
    elements.get('file').files = [new File(['synthetic'], 'sample.png', { type: 'image/png' })];
    const dispatched = Promise.withResolvers();
    const pending = Promise.withResolvers();
    const context = {
      document: { getElementById: (id) => elements.get(id), createElement: element },
      FormData,
      URL,
      Blob,
      AbortController,
      setTimeout,
      Image: function () {},
      Option: function () {},

      fetch: async (url) => {
        if (url !== stage) return { ok: false };
        dispatched.resolve();
        return pending.promise;
      },
    };
    const html = readFileSync(path.join(__dirname, '../../core/review.html'), 'utf8');
    vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/i)[1], context);
    const extracting = elements.get('scan').onclick();
    await dispatched.promise;
    elements.get('clear').onclick();
    pending.resolve({
      ok: stage === '/scan',
      json: async () => ({
        status: 'success',
        documentType: 'pan',
        confidence: 1,
        documentFields: { name: 'PRIVATE PERSON' },
      }),
    });
    await extracting;
    assert.equal(elements.get('raw').textContent, '');
    assert.equal(elements.get('status').textContent, 'Document cleared.');
    for (const id of ['json', 'csv', 'redact']) assert.equal(elements.get(id).disabled, true);
  });
}
