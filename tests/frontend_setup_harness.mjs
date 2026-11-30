import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

export function setupHarness(file, exportName, dependencies, props) {
  const hooks = [];
  const pending = [];
  let cursor = 0;
  const React = {
    createElement: (type, properties, ...children) => ({ type, props: { ...properties, children } }),
    useState(initial) {
      const slot = cursor++;
      if (!(slot in hooks)) hooks[slot] = typeof initial === 'function' ? initial() : initial;
      return [hooks[slot], value => { hooks[slot] = typeof value === 'function' ? value(hooks[slot]) : value; }];
    },
    useRef(initial) { const slot = cursor++; return hooks[slot] ||= { current: initial }; },
    useEffect(callback, deps) {
      const slot = cursor++;
      if (!(slot in hooks) || !deps || deps.some((item, index) => item !== hooks[slot]?.[index])) {
        hooks[slot] = deps; pending.push(callback);
      }
    },
  };
  const source = readFileSync(new URL(`../apps/web/src/${file}`, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React } }).outputText;
  const require = name => {
    if (name === 'react') return { ...React, default: React };
    if (name in dependencies) {
      const dependency = dependencies[name];
      return dependency?.__module ? loadModule(dependency.__module, dependency.dependencies, React) : dependency;
    }
    const component = name.split('/').at(-1);
    if (['RegionSelectors', 'TemplateUploadPanel', 'TemplateDetails'].includes(component)) {
      return component === 'RegionSelectors' ? { RegionPair: 'RegionPair' } : { [component]: component };
    }


    throw new Error(`Unexpected dependency ${name}`);
  };
  const exports = {};
  new Function('require', 'exports', code)(require, exports);
  const render = () => { cursor = 0; return exports[exportName](props); };
  const settle = async () => {
    render(); pending.splice(0).forEach(callback => callback());
    for (let i = 0; i < 8; i++) { await Promise.resolve(); render(); }
    return render();
  };
  const find = (node, type) => {
    if (!node || typeof node !== 'object') return null;
    if (node.type === type) return node;
    for (const child of (node.props?.children || []).flat(Infinity)) { const match = find(child, type); if (match) return match; }
    return null;
  };
  return { render, settle, find };
}

function loadModule(file, dependencies, React) {
  const source = readFileSync(new URL(`../apps/web/src/${file}`, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React } }).outputText;
  const require = name => name === 'react' ? { ...React, default: React } : dependencies[name];
  const exports = {};
  new Function('require', 'exports', code)(require, exports);
  return exports;
}

export function testStorage(t) {
  const prior = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  const values = new Map();
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key),
  } });
  t.after(() => prior ? Object.defineProperty(globalThis, 'localStorage', prior) : delete globalThis.localStorage);
  return values;
}
