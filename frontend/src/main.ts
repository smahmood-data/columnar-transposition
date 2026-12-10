// Canonical TypeScript source for the dependency-free browser UI.
// web/app.js is the browser-ready copy served by server.py so the project can
// run without a package install or bundler.

const DEFAULT_MESSAGE = 'THIS IS A MESSAGE TO SHOW HOW A COLUMNAR TRANSPOSITION WORKS';
const DEFAULT_KEY = 'ABCDE';

type Operation = 'encrypt' | 'decrypt';
type TextMode = 'letters' | 'all';
type ColumnOrder = 'left_to_right' | 'alphabetical';
type PaddingTrimMode = 'none' | 'kept' | 'exact' | 'trailing';

interface KeyColumn {
  index: number;
  label: string;
  rank: number;
}

interface ColumnChunk extends KeyColumn {
  text: string;
}

interface Trace {
  operation: Operation;
  text_mode: TextMode;
  column_order: ColumnOrder;
  key: string;
  key_columns: KeyColumn[];
  read_order: number[];
  normalized_input: string;
  working_text: string;
  grid: string[][];
  column_chunks: ColumnChunk[];
  result: string;
  input_length: number;
  working_length: number;
  output_length: number;
  padding: string | null;
  padding_added: number;
  padding_removed: number;
  padding_trim_mode: PaddingTrimMode;
  trim_padding: boolean;
  stage_description: string;
}

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const esc = (value: unknown): string => String(value)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;')
  .replaceAll("'", '&#039;');

const els = {
  message: $('messageInput') as HTMLTextAreaElement,
  key: $('keyInput') as HTMLInputElement,
  operationButtons: Array.from(document.querySelectorAll<HTMLButtonElement>('[data-operation]')),
  textMode: $('textMode') as HTMLSelectElement,
  columnOrder: $('columnOrder') as HTMLSelectElement,
  padding: $('padding') as HTMLSelectElement,
  trimPadding: $('trimPadding') as HTMLInputElement,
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
  copyButton: $('copyButton') as HTMLButtonElement,
  useOutputButton: $('useOutputButton') as HTMLButtonElement,
  resetButton: $('resetButton') as HTMLButtonElement,
};

let operation: Operation = 'encrypt';
let lastTrace: Trace | null = null;
let requestId = 0;
let scheduledRun: number | undefined;
let knownPaddingCount: number | null = null;

function setStatus(label: string, isError = false): void {
  els.statusPill.classList.toggle('error', isError);
  els.statusPill.innerHTML = `<span class="status-dot"></span>${esc(label)}`;
}

function renderKeyPreview(keyColumns: KeyColumn[]): void {
  els.keyPreview.innerHTML = keyColumns.length
    ? keyColumns.map((column) => `<div class="key-cell"><strong>${esc(column.label)}</strong><small>${column.rank}</small></div>`).join('')
    : '<span class="field-note">Type a key to see its column ranks.</span>';
}

function renderMatrix(trace: Trace): void {
  const rankByColumn = new Map(trace.read_order.map((columnIndex, readIndex) => [columnIndex, readIndex + 1]));
  const minTableWidth = Math.max(500, trace.key_columns.length * 38 + 40);
  const headers = trace.key_columns.map((column) => `<th class="key-letter">${esc(column.label)}</th>`).join('');
  const ranks = trace.key_columns.map((column) => `<th class="key-rank">${column.rank}</th>`).join('');
  const rows = trace.grid.map((row, rowIndex) => {
    const cells = trace.key_columns.map((column) => {
      const value = row[column.index];
      const blank = value === undefined || value === '';
      const readOrder = rankByColumn.get(column.index) ?? '';
      const cellValue = blank
        ? '·'
        : value === ' '
          ? '<span class="space-char" title="Space">␣</span>'
          : esc(value);
      return `<td class="${blank ? 'blank' : readOrder === 1 ? 'read-first' : ''}">${cellValue}${!blank ? `<span class="cell-order">${readOrder}</span>` : ''}</td>`;
    }).join('');
    return `<tr><th class="row-label">${rowIndex + 1}</th>${cells}</tr>`;
  }).join('');

  els.matrixContainer.innerHTML = `<table class="matrix-table" style="min-width: ${minTableWidth}px"><thead><tr><th class="row-label">#</th>${headers}</tr><tr><th class="row-label">rank</th>${ranks}</tr></thead><tbody>${rows}</tbody></table>`;
}

function renderChunks(trace: Trace): void {
  els.orderChip.textContent = trace.read_order
    .map((index) => `${trace.key_columns[index].label}(${index + 1})`)
    .join(' → ');
  els.chunkList.innerHTML = trace.column_chunks.map((chunk, index) => `
    <div class="chunk">
      <div class="chunk-top"><span>${index + 1}. ${esc(chunk.label)} · col ${chunk.index + 1}</span><span class="chunk-rank">rank ${chunk.rank}</span></div>
      <div class="chunk-text">${esc(chunk.text || '∅')}</div>
    </div>`).join('');
}

function formatPaddingMeta(trace: Trace): string {
  const plural = (count: number): string => (count === 1 ? 'character' : 'characters');
  if (trace.operation === 'encrypt') {
    if (trace.padding_added) {
      return `${trace.padding_added} ${trace.padding} padding ${plural(trace.padding_added)} added`;
    }
    return trace.padding ? `Padding ${trace.padding} · no fill needed` : 'No padding';
  }
  if (trace.padding_removed) {
    if (trace.padding_trim_mode === 'exact') {
      return `${trace.padding_removed} ${trace.padding} padding ${plural(trace.padding_removed)} removed (exact count)`;
    }
    return `${trace.padding_removed} trailing ${trace.padding} padding ${plural(trace.padding_removed)} stripped`;
  }
  if (trace.padding) {
    return trace.trim_padding
      ? `Padding ${trace.padding} · no trailing pad characters found`
      : `Padding ${trace.padding} · kept (removal unchecked)`;
  }
  return 'No padding';
}

function formatExplainNote(trace: Trace): string {
  if (trace.operation === 'encrypt') {
    return trace.column_order === 'left_to_right'
      ? 'Sequential order reads columns 1, 2, 3… from left to right.'
      : 'Keyword order ranks key letters A–Z, with tied letters ranked left to right.';
  }
  if (trace.padding && trace.trim_padding) {
    if (trace.padding_trim_mode === 'exact') {
      return `Decryption rebuilds columns by read order, reads rows left to right, and removes the exact ${trace.padding_removed} pad ${trace.padding_removed === 1 ? 'character' : 'characters'} added during encryption.`;
    }
    return `Decryption rebuilds columns by read order, reads rows left to right, and strips trailing ${esc(trace.padding)} pad letters. Note: if the original text ended with ${esc(trace.padding)}, trailing strip removes it too unless decrypted via "Use output".`;
  }
  return 'Decryption reverses the same column route, then reads the rebuilt rows from left to right.';
}

function renderTrace(trace: Trace): void {
  lastTrace = trace;
  els.copyButton.disabled = false;
  els.useOutputButton.disabled = false;
  setStatus('Live trace');
  els.visualTitle.textContent = trace.operation === 'encrypt' ? 'Encryption in progress' : 'Decryption in progress';
  els.resultLabel.textContent = trace.operation === 'encrypt' ? 'Ciphertext' : 'Recovered plaintext';
  els.resultText.classList.remove('error-message');
  els.resultText.textContent = trace.result || '∅';

  els.resultMeta.textContent = `${trace.output_length} output characters · ${formatPaddingMeta(trace)}`;
  els.matrixCaption.textContent = trace.operation === 'encrypt' ? 'Rows fill left-to-right' : 'Ciphertext fills columns by rank';
  els.chunksLabel.textContent = trace.operation === 'encrypt' ? 'Column reads' : 'Column fills';
  els.chunksCaption.textContent = trace.operation === 'encrypt'
    ? (trace.column_order === 'left_to_right' ? 'Columns are read left-to-right' : 'Columns are read by alphabetical key rank')
    : 'Chunks are assigned in the same order used during encryption';
  els.explainNote.innerHTML = `<strong>Note:</strong> ${formatExplainNote(trace)}`;

  renderKeyPreview(trace.key_columns);
  renderMatrix(trace);
  renderChunks(trace);
}

function renderError(message: string): void {
  lastTrace = null;
  els.copyButton.disabled = true;
  els.useOutputButton.disabled = true;
  setStatus('Needs input', true);
  els.resultText.classList.add('error-message');
  els.resultText.textContent = message;
  els.resultMeta.textContent = '';
  els.matrixContainer.innerHTML = '<div class="field-note">The grid will appear once the message and key are valid.</div>';
  els.chunkList.innerHTML = '';
  els.orderChip.textContent = '—';
  renderKeyPreview([]);
}

async function runTransform(): Promise<void> {
  if (scheduledRun !== undefined) {
    window.clearTimeout(scheduledRun);
    scheduledRun = undefined;
  }
  const currentRequest = ++requestId;
  setStatus('Updating…');
  const payload = {
    text: els.message.value,
    key: els.key.value,
    operation,
    text_mode: els.textMode.value as TextMode,
    column_order: els.columnOrder.value as ColumnOrder,
    padding: els.padding.value === 'none' ? null : els.padding.value,
    trim_padding: els.trimPadding.checked,
    padding_count: operation === 'decrypt' ? knownPaddingCount : null,
  };

  try {
    const response = await fetch('/api/transform', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json() as Trace & { error?: string };
    if (currentRequest !== requestId) return;
    if (!response.ok) throw new Error(data.error || 'The transformation could not be completed.');
    renderTrace(data);
  } catch (error) {
    if (currentRequest !== requestId) return;
    renderError(error instanceof Error ? error.message : 'The transformation could not be completed.');
  }
}

function scheduleTransform(): void {
  if (scheduledRun !== undefined) window.clearTimeout(scheduledRun);
  scheduledRun = window.setTimeout(() => void runTransform(), 260);
}

function updateModeCopy(): void {
  const lettersOnly = els.textMode.value === 'letters';
  els.messageLabelHint.textContent = operation === 'encrypt' ? 'to encrypt' : 'to decrypt';
  els.messageHint.textContent = lettersOnly
    ? 'Letters are uppercased and spaces are removed for the classic format.'
    : 'Every character travels through the grid, including spaces and punctuation.';
}

els.operationButtons.forEach((button) => button.addEventListener('click', () => {
  operation = button.dataset.operation as Operation;
  knownPaddingCount = null;
  els.operationButtons.forEach((item) => item.classList.toggle('active', item === button));
  updateModeCopy();
  void runTransform();
}));

[els.message, els.key].forEach((element) => {
  element.addEventListener('input', () => {
    knownPaddingCount = null;
    updateModeCopy();
    scheduleTransform();
  });
});

[els.textMode, els.columnOrder, els.padding].forEach((element) => {
  element.addEventListener('change', () => {
    knownPaddingCount = null;
    updateModeCopy();
    void runTransform();
  });
});

els.trimPadding.addEventListener('change', () => {
  updateModeCopy();
  void runTransform();
});

els.copyButton.addEventListener('click', async () => {
  if (!lastTrace) return;
  try {
    if (!navigator.clipboard?.writeText) {
      throw new Error('Clipboard API unavailable');
    }
    await navigator.clipboard.writeText(lastTrace.result);
    const original = els.copyButton.textContent;
    els.copyButton.textContent = 'Copied';
    window.setTimeout(() => { els.copyButton.textContent = original; }, 900);
  } catch {
    setStatus('Copy failed', true);
  }
});

els.useOutputButton.addEventListener('click', () => {
  if (!lastTrace) return;
  const switchingToDecrypt = operation === 'encrypt';
  knownPaddingCount = switchingToDecrypt ? lastTrace.padding_added : null;
  els.message.value = lastTrace.result;
  operation = switchingToDecrypt ? 'decrypt' : 'encrypt';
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
  knownPaddingCount = null;
  operation = 'encrypt';
  els.operationButtons.forEach((button) => button.classList.toggle('active', button.dataset.operation === operation));
  updateModeCopy();
  void runTransform();
});

updateModeCopy();
void runTransform();
