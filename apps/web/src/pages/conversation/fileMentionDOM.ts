import { fileType, FILE_ICONS, FILE_ICON_PATH } from './fileMentionOptions';
import type { FileMentionDraft, FileMentionOption } from './fileMentionTypes';

export const MENTION_ATTRIBUTE = 'data-file-mention';
export function readMentionDraft(root: HTMLElement, options: FileMentionOption[], files: File[]): FileMentionDraft {
  const byKey = new Map(options.map(item => [item.key, item]));
  const ids = new Set<string>(), indexes = new Set<number>();
  const read = (node: Node): string => {
    if (node.nodeType === 3) return node.nodeValue || '';
    if (node.nodeType !== 1) return '';
    const element = node as HTMLElement;
    if (element.hasAttribute(MENTION_ATTRIBUTE)) {
      const option = byKey.get(element.getAttribute(MENTION_ATTRIBUTE)!);
      if (!option) return '';
      if (option.uploadedId) ids.add(option.uploadedId);
      if (option.pendingFile) { const index = files.indexOf(option.pendingFile); if (index >= 0) indexes.add(index); }
      return '@' + option.name;
    }
    if (element.tagName === 'BR') return '\n';
    let value = Array.from(node.childNodes).map(read).join('');
    if (['DIV', 'P'].includes(element.tagName) && value === '\n' && element.childNodes.length === 1) value = '';
    return ['DIV', 'P'].includes(element.tagName) && element.previousSibling ? '\n' + value : value;
  };
  const text = Array.from(root.childNodes).map(read).join('');
  return { text, refs: { ...(ids.size ? { referenced_file_ids: [...ids] } : {}),
    ...(indexes.size ? { referenced_upload_indexes: [...indexes] } : {}) } };
}
export function createMentionChip(option: FileMentionOption, onRemove: () => void, canRemove = () => true): HTMLElement {
  const chip = document.createElement('span'); chip.setAttribute(MENTION_ATTRIBUTE, option.key);
  chip.contentEditable = 'false'; chip.className = 'inline-flex max-w-full items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-1.5 align-middle text-xs text-blue-900';
  chip.setAttribute('aria-label', `文件引用 ${option.name}`); chip.title = option.name;
  const icon = FILE_ICONS[fileType(option.name, option.mediaType)], ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg'); svg.setAttribute('viewBox', '0 0 20 23');
  svg.setAttribute('width', '16'); svg.setAttribute('height', '18'); svg.setAttribute('aria-hidden', 'true');
  svg.style.color = icon.color; svg.style.flexShrink = '0';
  const path = document.createElementNS(ns, 'path'); path.setAttribute('d', FILE_ICON_PATH);
  path.setAttribute('fill', 'none'); path.setAttribute('stroke', 'currentColor'); path.setAttribute('stroke-width', '1.4');
  const label = document.createElementNS(ns, 'text'); label.setAttribute('x', '10'); label.setAttribute('y', '16');
  label.setAttribute('text-anchor', 'middle'); label.setAttribute('font-size', '5.5'); label.setAttribute('fill', 'currentColor'); label.textContent = icon.label;
  svg.append(path, label);
  const name = document.createElement('span'); name.textContent = '@' + option.name; name.className = 'max-w-48 truncate';
  const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = '×';
  remove.setAttribute('aria-label', `移除文件引用 ${option.name}`); remove.className = 'rounded px-1 text-blue-600 hover:bg-blue-100';
  remove.addEventListener('mousedown', event => event.preventDefault());
  remove.addEventListener('click', event => { event.preventDefault(); if (!remove.disabled && canRemove()) { chip.remove(); onRemove(); } });
  chip.append(svg, name, remove); return chip;
}
export function pruneMentionChips(root: HTMLElement, options: FileMentionOption[]): boolean {
  const keys = new Set(options.map(item => item.key)); let changed = false;
  for (const chip of root.querySelectorAll<HTMLElement>(`[${MENTION_ATTRIBUTE}]`)) {
    if (!keys.has(chip.getAttribute(MENTION_ATTRIBUTE)!)) { chip.remove(); changed = true; }
  }
  return changed;
}
export function selectionInside(root: HTMLElement): Range | null {
  const selection = window.getSelection();
  if (!selection?.rangeCount) return null;
  const range = selection.getRangeAt(0);
  return root.contains(range.startContainer) && root.contains(range.endContainer) ? range.cloneRange() : null;
}
export function placeCaret(range: Range) {
  const selection = window.getSelection(); selection?.removeAllRanges(); selection?.addRange(range);
}
export function insertPlainText(root: HTMLElement, text: string, range = selectionInside(root)) {
  if (!range) { range = document.createRange(); range.selectNodeContents(root); range.collapse(false); }
  range.deleteContents(); const node = document.createTextNode(text); range.insertNode(node);
  range.setStart(node, text.length); range.collapse(true); placeCaret(range); return range;
}
export function atQuery(root: HTMLElement): { query: string; range: Range } | null {
  const caret = selectionInside(root);
  if (!caret?.collapsed) return null;
  let node = caret.startContainer, offsetAtCaret = caret.startOffset;
  if (node.nodeType !== 3) {
    const previous = node.childNodes[offsetAtCaret - 1];
    if (previous?.nodeType !== 3) return null;
    node = previous; offsetAtCaret = (node.nodeValue || '').length;
  }
  if (node.parentElement?.closest(`[${MENTION_ATTRIBUTE}]`)) return null;
  const segments = [{ node, text: (node.nodeValue || '').slice(0, offsetAtCaret) }];
  for (let previous = node.previousSibling; previous?.nodeType === 3; previous = previous.previousSibling) {
    segments.unshift({ node: previous, text: previous.nodeValue || '' });
  }
  const prefix = segments.map(segment => segment.text).join('');
  const match = /(?:^|[^A-Za-z0-9._%+@-])@([^@\r\n\u2028\u2029]{0,100})$/.exec(prefix);
  if (!match) return null;
  const range = caret.cloneRange(); let offset = prefix.length - match[1].length - 1;
  for (const segment of segments) {
    if (offset < segment.text.length) { range.setStart(segment.node, offset); break; }
    offset -= segment.text.length;
  }
  return { query: match[1], range };
}
export function caretPrefixCharacter(root: HTMLElement): string {
  const caret = selectionInside(root); if (!caret?.collapsed) return '';
  let node: Node | null = caret.startContainer, offset = caret.startOffset;
  if (node.nodeType !== 3) { node = node.childNodes[offset - 1] || null; offset = (node?.nodeValue || '').length; }
  if (node?.nodeType !== 3 || node.parentElement?.closest(`[${MENTION_ATTRIBUTE}]`)) return '';
  if (offset) return (node.nodeValue || '')[offset - 1] || '';
  for (node = node.previousSibling; node?.nodeType === 3; node = node.previousSibling) {
    const text = node.nodeValue || ''; if (text) return text[text.length - 1];
  }
  return '';
}
export function removeAdjacentChip(root: HTMLElement, backwards: boolean): boolean {
  const caret = selectionInside(root); if (!caret?.collapsed) return false;
  let node: Node | null = caret.startContainer;
  if (node.nodeType === 3) {
    const value = node.nodeValue || '';
    const boundary = backwards ? value.slice(0, caret.startOffset) : value.slice(caret.startOffset);
    if (boundary && !/^\s$/.test(boundary)) return false;
    node = backwards ? node.previousSibling : node.nextSibling;
  } else node = (node as Element).childNodes[caret.startOffset - (backwards ? 1 : 0)] || null;
  if (!(node instanceof HTMLElement) || !node.hasAttribute(MENTION_ATTRIBUTE)) return false;
  node.remove(); return true;
}
