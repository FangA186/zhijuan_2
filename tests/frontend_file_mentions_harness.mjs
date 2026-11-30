import { readFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const directory = resolve('apps/web/src/pages/conversation');
export function loadMentionModule(name, overrides = {}) {
  const cache = new Map();
  const load = file => {
    const path = ['.ts', '.tsx', ''].map(ext => file + ext).find(existsSync);
    if (cache.has(path)) return cache.get(path);
    const exports = {}; cache.set(path, exports);
    const code = ts.transpileModule(readFileSync(path, 'utf8'), { compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
    } }).outputText;
    new Function('require', 'exports', code)(dep => {
      if (dep in overrides) return overrides[dep];
      if (dep === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) };
      if (dep.startsWith('.')) return load(resolve(dirname(path), dep));
      throw Error('Unexpected dependency ' + dep);
    }, exports);
    return exports;
  };
  return load(resolve(directory, name));
}
export class MiniNode {
  constructor(tag = '', value = null) { this.tagName = tag.toUpperCase(); this.nodeType = tag ? 1 : 3;
    this.nodeValue = value; this.childNodes = []; this.parentNode = null; this.attributes = new Map();
    this.style = {}; this.events = new Map(); this.disabled = false; }
  setAttribute(key, value) { this.attributes.set(key, String(value)); }
  getAttribute(key) { return this.attributes.get(key) ?? null; }
  hasAttribute(key) { return this.attributes.has(key); }
  get parentElement() { return this.parentNode; }
  get previousSibling() { const list = this.parentNode?.childNodes; return list?.[list.indexOf(this) - 1] || null; }
  get nextSibling() { const list = this.parentNode?.childNodes; return list?.[list.indexOf(this) + 1] || null; }
  append(...nodes) { for (const node of nodes) { node.remove(); this.childNodes.push(node); node.parentNode = this; } }
  replaceChildren(...nodes) { for (const node of [...this.childNodes]) node.remove(); this.append(...nodes); }
  remove() { if (this.parentNode) { const list = this.parentNode.childNodes; list.splice(list.indexOf(this), 1); this.parentNode = null; } }
  get textContent() { return this.nodeType === 3 ? this.nodeValue : this.childNodes.map(node => node.textContent).join(''); }
  set textContent(value) { this.replaceChildren(new MiniNode('', String(value))); }
  set innerHTML(_) { throw Error('innerHTML forbidden'); }
  contains(node) { for (; node; node = node.parentNode) if (node === this) return true; return false; }
  closest(selector) { for (let n = this; n; n = n.parentNode) if (n.matches(selector)) return n; return null; }
  matches(selector) {
    if (selector.includes(' ')) { const [ancestor, target] = selector.split(' '); return this.matches(target) && Boolean(this.parentElement?.closest(ancestor)); }
    return selector.startsWith('[') ? this.hasAttribute(selector.slice(1, -1)) : this.tagName === selector.toUpperCase();
  }
  querySelectorAll(selector) {
    return this.childNodes.flatMap(node => node.nodeType === 1 ?
      [...(node.matches(selector) ? [node] : []), ...node.querySelectorAll(selector)] : []);
  }
  addEventListener(name, listener) { this.events.set(name, listener); }
  dispatch(name) { this.events.get(name)?.({ preventDefault() {} }); }
  focus() {}
}
export function miniDOM() {
  const previous = { document: globalThis.document, window: globalThis.window, HTMLElement: globalThis.HTMLElement };
  let current = null;
  const makeRange = () => ({
    startContainer: null, endContainer: null, startOffset: 0, endOffset: 0,
    get collapsed() { return this.startContainer === this.endContainer && this.startOffset === this.endOffset; },
    setStart(node, index) { this.startContainer = node; this.startOffset = index; },
    setEnd(node, index) { this.endContainer = node; this.endOffset = index; },
    selectNodeContents(node) { this.setStart(node, 0); this.setEnd(node, node.childNodes.length); },
    collapse(start = false) { if (start) this.setEnd(this.startContainer, this.startOffset); else this.setStart(this.endContainer, this.endOffset); },
    deleteContents() {
      if (this.startContainer !== this.endContainer || this.startContainer.nodeType !== 3) throw Error('Unsupported fake range');
      const node = this.startContainer; node.nodeValue = node.nodeValue.slice(0, this.startOffset) + node.nodeValue.slice(this.endOffset); this.collapse(true);
    },
    insertNode(node) {
      const anchor = this.startContainer;
      if (anchor.nodeType === 3) {
        const parent = anchor.parentNode, index = parent.childNodes.indexOf(anchor);
        const after = new MiniNode('', anchor.nodeValue.slice(this.startOffset)); anchor.nodeValue = anchor.nodeValue.slice(0, this.startOffset);
        node.remove(); parent.childNodes.splice(index + 1, 0, node, after); node.parentNode = parent; after.parentNode = parent;
      } else { node.remove(); anchor.childNodes.splice(this.startOffset, 0, node); node.parentNode = anchor; }
    },
    cloneRange() { const copy = makeRange(); for (const key of ['startContainer', 'endContainer', 'startOffset', 'endOffset']) copy[key] = this[key]; return copy; },
  });
  globalThis.document = { createElement: tag => new MiniNode(tag), createElementNS: (_, tag) => new MiniNode(tag),
    createTextNode: value => new MiniNode('', value), createRange: makeRange };
  globalThis.HTMLElement = MiniNode;
  globalThis.window = { getSelection: () => ({ rangeCount: current ? 1 : 0, getRangeAt: () => current,
    removeAllRanges: () => { current = null; }, addRange: range => { current = range; } }) };
  return { element: tag => new MiniNode(tag), text: value => new MiniNode('', value),
    caret(node, offset) { current = makeRange(); current.setStart(node, offset); current.setEnd(node, offset); },
    restore() { for (const [key, value] of Object.entries(previous)) { if (value === undefined) delete globalThis[key]; else globalThis[key] = value; } } };
}
export function treeNodes(tree, type) {
  return Array.isArray(tree) ? tree.flatMap(child => treeNodes(child, type)) : tree && typeof tree === 'object'
    ? [...(tree.type === type ? [tree] : []), ...treeNodes(tree.props?.children, type)] : [];
}
