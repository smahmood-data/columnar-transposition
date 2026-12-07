const DEFAULT_MESSAGE = 'THIS IS A MESSAGE TO SHOW HOW A COLUMNAR TRANSPOSITION WORKS';
const DEFAULT_KEY = 'ABCDE';

const $ = (id) => document.getElementById(id);
const esc = (value) => String(value)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;')
  .replaceAll("'", '&#039;');

const els = {
  message: $('messageInput'),
  key: $('keyInput'),
  operationButtons: Array.from(document.querySelectorAll('[data-operation]')),
  textMode: $('textMode'),
  columnOrder: $('columnOrder'),
  padding: $('padding'),
  trimPadding: $('trimPadding'),
  messageLabelHint: $('messageLabelHint'),
  messageHint: $('messageHint'),
  keyPreview: $('keyPreview'),
  visualTitle: $('visualTitle'),
  statusPill: $('statusPill'),
  resultLabel: $('resultLabel'),
  resultText: $('resultText'),
  resultMeta: $('resultMeta'),
  matrixCaption: $('matrixCaption'),
  matrixContainer: $('matrixContainer'),
  chunksLabel: $('chunksLabel'),
  chunksCaption: $('chunksCaption'),
  orderChip: $('orderChip'),
  chunkList: $('chunkList'),
  explainNote: $('explainNote'),
  copyButton: $('copyButton'),
  useOutputButton: $('useOutputButton'),
  resetButton: $('resetButton'),
  flowSteps: Array.from(document.querySelectorAll('.flow-step')),
};

let operation = 'encrypt';
let lastTrace = null;
let requestId = 0;
let scheduledRun;

function setStatus(label, isError = false) {
  els.statusPill.classList.toggle('error', isError);
  els.statusPill.innerHTML = `<span class="status-dot"></span>${esc(label)}`;
}

function renderKeyPreview(keyColumns) {
  els.keyPreview.innerHTML = keyColumns.length
    ? keyColumns.map((column) => `<div class="key-cell"><strong>${esc(column.label)}</strong><small>${column.rank}</small></div>`).join('')
    : '<span class="field-note">Type a key to see its column ranks.</span>';
}

function setFlow(active) {
  els.flowSteps.forEach((step, index) => step.classList.toggle('active', index <= active));
}

function renderMatrix(trace) {
  const rankByColumn = new Map(trace.read_order.map((columnIndex, readIndex) => [columnIndex, readIndex + 1]));
  const headers = trace.key_columns.map((column) => `<th class="key-letter">${esc(column.label)}</th>`).join('');
  const ranks = trace.key_columns.map((column) => `<th class="key-rank">${column.rank}</th>`).join('');
  const rows = trace.grid.map((row, rowIndex) => {
    const cells = trace.key_columns.map((column) => {
      const value = row[column.index];
      const blank = value === undefined || value === '';
      const readOrder = rankByColumn.get(column.index) ?? '';
      return `<td class="${blank ? 'blank' : readOrder === 1 ? 'read-first' : ''}">${blank ? '·' : esc(value)}${!blank ? `<span class="cell-order">${readOrder}</span>` : ''}</td>`;
    }).join('');
    return `<tr><th class="row-label">${rowIndex + 1}</th>${cells}</tr>`;
  }).join('');

  els.matrixContainer.innerHTML = `<table class="matrix-table"><thead><tr><th class="row-label">#</th>${headers}</tr><tr><th class="row-label">rank</th>${ranks}</tr></thead><tbody>${rows}</tbody></table>`;
}

function renderChunks(trace) {
  els.orderChip.textContent = trace.read_order.map((index) => trace.key_columns[index].rank).join(' → ');
  els.chunkList.innerHTML = trace.column_chunks.map((chunk, index) => `
    <div class="chunk">
      <div class="chunk-top"><span>${index + 1}. ${esc(chunk.label)} · col ${chunk.index + 1}</span><span class="chunk-rank">rank ${chunk.rank}</span></div>
      <div class="chunk-text">${esc(chunk.text || '∅')}</div>
    </div>`).join('');
}

function renderTrace(trace) {
  lastTrace = trace;
  setStatus('Live trace');
  els.visualTitle.textContent = trace.operation === 'encrypt' ? 'Encryption in progress' : 'Decryption in progress';
  els.resultLabel.textContent = trace.operation === 'encrypt' ? 'Ciphertext' : 'Recovered plaintext';
  els.resultText.classList.remove('error-message');
  els.resultText.textContent = trace.result || '∅';

  const paddingMeta = trace.padding_added
    ? `${trace.padding_added} ${trace.padding} padding ${trace.padding_added === 1 ? 'character' : 'characters'} added`
    : trace.padding_removed
      ? `${trace.padding_removed} ${trace.padding} padding ${trace.padding_removed === 1 ? 'character' : 'characters'} trimmed`
      : trace.padding ? `Padding ${trace.padding} · no fill needed` : 'No padding';
  els.resultMeta.textContent = `${trace.output_length} output characters · ${paddingMeta}`;
  els.matrixCaption.textContent = trace.operation === 'encrypt' ? 'Rows fill left-to-right' : 'Ciphertext fills columns by rank';
  els.chunksLabel.textContent = trace.operation === 'encrypt' ? 'Column reads' : 'Column fills';
  els.chunksCaption.textContent = trace.operation === 'encrypt'
    ? (trace.column_order === 'left_to_right' ? 'Columns are read left-to-right' : 'Columns are read by alphabetical key rank')
    : 'Chunks are assigned in the same order used during encryption';
  els.explainNote.innerHTML = `<strong>Note:</strong> ${trace.operation === 'encrypt'
    ? (trace.column_order === 'left_to_right' ? 'Lecture order keeps columns left-to-right.' : 'Keyword order ranks the key alphabetically, with ties staying left-to-right.')
    : 'Decryption reverses the same column route, then reads the rebuilt rows from left to right.'}`;

  renderKeyPreview(trace.key_columns);
  renderMatrix(trace);
  renderChunks(trace);
  setFlow(2);
}

function renderError(message) {
  lastTrace = null;
  setStatus('Needs input', true);
  els.resultText.classList.add('error-message');
  els.resultText.textContent = message;
  els.resultMeta.textContent = '';
  els.matrixContainer.innerHTML = '<div class="field-note">The grid will appear once the message and key are valid.</div>';
  els.chunkList.innerHTML = '';
  els.orderChip.textContent = '—';
  renderKeyPreview([]);
}

async function runTransform() {
  const currentRequest = ++requestId;
  setStatus('Updating…');
  const payload = {
    text: els.message.value,
    key: els.key.value,
    operation,
    text_mode: els.textMode.value,
    column_order: els.columnOrder.value,
    padding: els.padding.value === 'none' ? null : els.padding.value,
    trim_padding: els.trimPadding.checked,
  };

  try {
    const response = await fetch('/api/transform', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (currentRequest !== requestId) return;
    if (!response.ok) throw new Error(data.error || 'The transformation could not be completed.');
    renderTrace(data);
  } catch (error) {
    if (currentRequest !== requestId) return;
    renderError(error instanceof Error ? error.message : 'The transformation could not be completed.');
  }
}

function scheduleTransform() {
  if (scheduledRun !== undefined) window.clearTimeout(scheduledRun);
  scheduledRun = window.setTimeout(() => void runTransform(), 260);
}

function updateModeCopy() {
  const lettersOnly = els.textMode.value === 'letters';
  els.messageLabelHint.textContent = operation === 'encrypt' ? 'to encrypt' : 'to decrypt';
  els.messageHint.textContent = lettersOnly
    ? 'Letters are uppercased and spaces are removed for the classic format.'
    : 'Every character travels through the grid, including spaces and punctuation.';
}

els.operationButtons.forEach((button) => button.addEventListener('click', () => {
  operation = button.dataset.operation;
  els.operationButtons.forEach((item) => item.classList.toggle('active', item === button));
  updateModeCopy();
  scheduleTransform();
}));
[els.message, els.key, els.textMode, els.columnOrder, els.padding, els.trimPadding].forEach((element) => {
  element.addEventListener('input', () => { updateModeCopy(); scheduleTransform(); });
  element.addEventListener('change', () => { updateModeCopy(); scheduleTransform(); });
});

els.copyButton.addEventListener('click', async () => {
  if (!lastTrace) return;
  await navigator.clipboard?.writeText(lastTrace.result);
  const original = els.copyButton.textContent;
  els.copyButton.textContent = 'Copied';
  window.setTimeout(() => { els.copyButton.textContent = original; }, 900);
});

els.useOutputButton.addEventListener('click', () => {
  if (!lastTrace) return;
  els.message.value = lastTrace.result;
  operation = operation === 'encrypt' ? 'decrypt' : 'encrypt';
  els.operationButtons.forEach((button) => button.classList.toggle('active', button.dataset.operation === operation));
  updateModeCopy();
  void runTransform();
});

els.resetButton.addEventListener('click', () => {
  els.message.value = DEFAULT_MESSAGE;
  els.key.value = DEFAULT_KEY;
  els.textMode.value = 'letters';
  els.columnOrder.value = 'left_to_right';
  els.padding.value = 'none';
  els.trimPadding.checked = true;
  operation = 'encrypt';
  els.operationButtons.forEach((button) => button.classList.toggle('active', button.dataset.operation === operation));
  updateModeCopy();
  void runTransform();
});

updateModeCopy();
void runTransform();
