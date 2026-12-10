import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import module from 'node:module';
import path from 'node:path';
import vm from 'node:vm';

const root = path.resolve(import.meta.dirname, '..');
const appJsSource = fs.readFileSync(path.join(root, 'web/app.js'), 'utf8');
const mainTsSource = fs.readFileSync(path.join(root, 'frontend/src/main.ts'), 'utf8');

// 1. Verify TypeScript source strips cleanly to valid JS syntax.
const strippedTs = module.stripTypeScriptTypes(mainTsSource);
new vm.Script(strippedTs, { filename: 'frontend/src/main.ts' });
new vm.Script(appJsSource, { filename: 'web/app.js' });

// 2. Build a minimal DOM harness for web/app.js backed by real cipher.py via python3.
function createClassList() {
  const classes = new Set();
  return {
    add: (...names) => names.forEach((n) => classes.add(n)),
    remove: (...names) => names.forEach((n) => classes.delete(n)),
    toggle: (name, force) => {
      if (force === undefined) {
        if (classes.has(name)) {
          classes.delete(name);
          return false;
        }
        classes.add(name);
        return true;
      }
      if (force) classes.add(name);
      else classes.delete(name);
      return Boolean(force);
    },
    contains: (name) => classes.has(name),
  };
}

function createElement(id, initial = {}) {
  const listeners = new Map();
  return {
    id,
    value: initial.value ?? '',
    checked: initial.checked ?? false,
    disabled: false,
    textContent: '',
    innerHTML: '',
    dataset: initial.dataset ?? {},
    classList: createClassList(),
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    async dispatch(type) {
      const list = listeners.get(type) ?? [];
      for (const fn of list) {
        await fn({ target: this });
      }
    },
  };
}

const encryptBtn = createElement('btnEncrypt', { dataset: { operation: 'encrypt' } });
encryptBtn.classList.add('active');
const decryptBtn = createElement('btnDecrypt', { dataset: { operation: 'decrypt' } });

const elements = {
  messageInput: createElement('messageInput', { value: 'THIS IS A MESSAGE TO SHOW HOW A COLUMNAR TRANSPOSITION WORKS' }),
  keyInput: createElement('keyInput', { value: 'ABCDE' }),
  textMode: createElement('textMode', { value: 'letters' }),
  columnOrder: createElement('columnOrder', { value: 'left_to_right' }),
  padding: createElement('padding', { value: 'none' }),
  trimPadding: createElement('trimPadding', { checked: true }),
  messageLabelHint: createElement('messageLabelHint'),
  messageHint: createElement('messageHint'),
  keyPreview: createElement('keyPreview'),
  visualTitle: createElement('visualTitle'),
  statusPill: createElement('statusPill'),
  resultLabel: createElement('resultLabel'),
  resultText: createElement('resultText'),
  resultMeta: createElement('resultMeta'),
  matrixCaption: createElement('matrixCaption'),
  matrixContainer: createElement('matrixContainer'),
  chunksLabel: createElement('chunksLabel'),
  chunksCaption: createElement('chunksCaption'),
  orderChip: createElement('orderChip'),
  chunkList: createElement('chunkList'),
  explainNote: createElement('explainNote'),
  copyButton: createElement('copyButton'),
  useOutputButton: createElement('useOutputButton'),
  resetButton: createElement('resetButton'),
};

const fetchCalls = [];
function callCipherPython(payload) {
  const pyCode = [
    'import json, sys',
    'from cipher import transform',
    'p = json.loads(sys.argv[1])',
    'try:',
    '    res = transform(**p)',
    '    print(json.dumps({"ok": True, "data": res}))',
    'except ValueError as e:',
    '    print(json.dumps({"ok": False, "data": {"error": str(e)}}))',
  ].join('\n');
  const out = execFileSync('python3', ['-c', pyCode, JSON.stringify(payload)], { cwd: root, encoding: 'utf8' });
  return JSON.parse(out);
}

const pendingPromises = [];
const sandbox = {
  console,
  Map,
  Set,
  Array,
  Math,
  JSON,
  Error,
  String,
  Boolean,
  document: {
    getElementById: (id) => elements[id] ?? null,
    querySelectorAll: (selector) => (selector === '[data-operation]' ? [encryptBtn, decryptBtn] : []),
  },
  navigator: {
    clipboard: {
      copied: '',
      async writeText(text) {
        this.copied = text;
      },
    },
  },
  window: {
    setTimeout: (fn) => setTimeout(fn, 0),
    clearTimeout: (id) => clearTimeout(id),
  },
  fetch: (url, opts) => {
    assert.equal(url, '/api/transform');
    const payload = JSON.parse(opts.body);
    fetchCalls.push(payload);
    const { ok, data } = callCipherPython(payload);
    const p = Promise.resolve({
      ok,
      json: async () => data,
    });
    pendingPromises.push(p);
    return p;
  },
};

vm.runInNewContext(appJsSource, sandbox, { filename: 'web/app.js' });

async function flush() {
  await new Promise((r) => setTimeout(r, 20));
  await Promise.all(pendingPromises.splice(0));
  await new Promise((r) => setTimeout(r, 20));
}

await flush();

// Check default lecture example
assert.equal(elements.resultText.textContent, 'TSSOHOANIWHAASOLRSTOIMGHWUTPIRSEEOAMROOKISTWCNASNS');
assert.equal(elements.orderChip.textContent, 'A(1) → B(2) → C(3) → D(4) → E(5)');
assert.equal(elements.copyButton.disabled, false);
assert.equal(elements.useOutputButton.disabled, false);

// Check Keyword mode orderChip reflects actual column order, not 1 -> 2 -> ...
elements.messageInput.value = 'WE ARE DISCOVERED. FLEE AT ONCE';
elements.keyInput.value = 'ZEBRAS';
elements.columnOrder.value = 'alphabetical';
await elements.columnOrder.dispatch('change');
await flush();
assert.equal(elements.resultText.textContent, 'EVLNACDTESEAROFODEECWIREE');
assert.equal(elements.orderChip.textContent, 'A(5) → B(3) → E(2) → R(4) → S(6) → Z(1)');

// Check Use output + trimPadding toggle preserves knownPaddingCount
elements.messageInput.value = 'HELLOX';
elements.keyInput.value = 'ABCDE';
elements.columnOrder.value = 'left_to_right';
elements.padding.value = 'X';
await elements.padding.dispatch('change');
await flush();
const ciphertextWithPadding = elements.resultText.textContent;
assert.equal(ciphertextWithPadding, 'HXEXLXLXOX');

await elements.useOutputButton.dispatch('click');
await flush();
assert.equal(elements.resultText.textContent, 'HELLOX');
assert.match(elements.resultMeta.textContent, /4 X padding characters removed \(exact count\)/);

// Uncheck trimPadding -> keeps padding
elements.trimPadding.checked = false;
await elements.trimPadding.dispatch('change');
await flush();
assert.equal(elements.resultText.textContent, 'HELLOXXXXX');

// Re-check trimPadding -> knownPaddingCount was preserved, still recovers HELLOX!
elements.trimPadding.checked = true;
await elements.trimPadding.dispatch('change');
await flush();
assert.equal(elements.resultText.textContent, 'HELLOX');

// Manual decrypt (click Decrypt button, clearing knownPaddingCount) strips trailing X's per flowchart
await decryptBtn.dispatch('click');
await flush();
assert.equal(elements.resultText.textContent, 'HELLO');
assert.match(elements.resultMeta.textContent, /5 trailing X padding characters stripped/);

// Space rendering in textMode='all'
await encryptBtn.dispatch('click');
elements.messageInput.value = 'A B';
elements.keyInput.value = 'KEY';
elements.textMode.value = 'all';
elements.padding.value = 'none';
await elements.padding.dispatch('change');
await flush();
assert.match(elements.matrixContainer.innerHTML, /<span class="space-char" title="Space">␣<\/span>/);

// Error state disables Copy & Use output, then recovers
elements.keyInput.value = '   ';
await elements.keyInput.dispatch('input');
await flush();
assert.equal(elements.copyButton.disabled, true);
assert.equal(elements.useOutputButton.disabled, true);
assert.equal(elements.resultText.textContent, 'Enter a key with at least one usable character.');

console.log(`Frontend JS & TypeScript checks passed (${fetchCalls.length} API calls verified).`);
