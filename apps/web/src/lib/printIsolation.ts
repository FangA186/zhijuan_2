import type { GeneratedCandidate } from '../types/candidate';
import { makeExamPublicProjection } from './projection';

export interface IsolatedPrintOptions {
  title: string;
  paperSize?: 'A4' | 'A3';
  fontSizePt?: number;
  documentRef?: Document;
}

const RESOURCE_TIMEOUT_MS = 10000;

export function makeStudentPrintCandidates(candidates: GeneratedCandidate[]): GeneratedCandidate[] {
  return makeExamPublicProjection(candidates).map(publicQuestion => ({
    public: publicQuestion,
    private: { answers: [] },
  }));
}

const HTML_ENTITIES: Record<string, string> = {
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
};
const escapeAttribute = (value: string): string => value.replace(/[&<>"']/g, char => HTML_ENTITIES[char]);

function copiedStyles(documentRef: Document): string {
  const links = Array.from(documentRef.querySelectorAll<HTMLLinkElement>('link[rel~="stylesheet"]'))
    .filter(link => link.href)
    .map(link => `<link rel="stylesheet" href="${escapeAttribute(link.href)}">`).join('');
  const styles = Array.from(documentRef.querySelectorAll<HTMLStyleElement>('style'))
    .map(style => `<style>${(style.textContent || '').replace(/<\/style/gi, '<\\/style')}</style>`).join('');
  return links + styles;
}

function serializedPaper(root: HTMLElement): string {
  const sourceControls = Array.from(root.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('input, textarea'));
  const clone = root.cloneNode(true) as HTMLElement;
  clone.querySelectorAll('script, iframe, object, embed').forEach(node => node.remove());
  clone.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('input, textarea').forEach((control, index) => {
    const value = sourceControls[index]?.value ?? control.value;
    const text = clone.ownerDocument.createElement('span');
    text.className = `${control.className} block`;
    text.textContent = value;
    control.replaceWith(text);
  });
  return clone.outerHTML;
}

function withTimeout<T>(promise: Promise<T>, message: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout>;
  return Promise.race([promise, new Promise<T>((_, reject) => {
    timer = setTimeout(() => reject(new Error(message)), RESOURCE_TIMEOUT_MS);
  })]).finally(() => clearTimeout(timer));
}

async function waitForPrintStyles(documentRef: Document): Promise<void> {
  const pending = Array.from(documentRef.querySelectorAll<HTMLLinkElement>('link[rel~="stylesheet"]'))
    .filter(link => !link.sheet);
  await withTimeout(Promise.all(pending.map(link => new Promise<void>((resolve, reject) => {
    link.addEventListener('load', () => resolve(), { once: true });
    link.addEventListener('error', () => reject(new Error('打印样式加载失败。')), { once: true });
    if (link.sheet) resolve();
  }))), '打印样式加载超时。');
  if (documentRef.fonts) {
    await withTimeout(documentRef.fonts.ready.then(() => undefined), '数学字体加载超时。');
    if (Array.from(documentRef.fonts).some(font => font.status === 'error')) throw new Error('打印字体加载失败。');
  }
}

export function buildIsolatedPrintHtml(root: HTMLElement, options: IsolatedPrintOptions): string {
  if (!root?.outerHTML) throw new Error('找不到可打印的试卷内容，已停止打印。');
  const documentRef = options.documentRef || root.ownerDocument;
  const pageSize = options.paperSize === 'A3' ? 'A3' : 'A4';
  const fontSize = [10, 11, 12, 14].includes(options.fontSizePt || 11) ? options.fontSizePt || 11 : 11;
  const baseUrl = escapeAttribute(documentRef.baseURI);
  const title = escapeAttribute(options.title);
  const paper = serializedPaper(root);
  return `<!doctype html><html><head><meta charset="utf-8"><base href="${baseUrl}"><title>${title}</title>`
    + copiedStyles(documentRef)
    + `<style>@page{size:${pageSize} portrait;margin:12mm}html,body{margin:0;padding:0;background:#fff;color:#111}`
    + `body{font-size:${fontSize}pt}#exam-isolated-print-root{width:100%;max-width:none!important;margin:0!important;`
    + `padding:0!important;max-height:none!important;overflow:visible!important;box-shadow:none!important;border:0!important;border-radius:0!important}`
    + `[data-exam-print-root]{width:100%!important;max-width:none!important;margin:0!important;padding:0!important;`
    + `max-height:none!important;overflow:visible!important;box-shadow:none!important;border:0!important;border-radius:0!important}`
    + `#exam-isolated-print-root input,#exam-isolated-print-root textarea{border:0!important;outline:0!important;background:transparent!important}`
    + `@media print{*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}</style></head><body>`
    + `<main id="exam-isolated-print-root">${paper}</main></body></html>`;
}

export async function printIsolatedElement(root: HTMLElement | null, options: IsolatedPrintOptions): Promise<void> {
  if (!root) throw new Error('找不到可打印的试卷内容，已停止打印。');
  const documentRef = options.documentRef || root.ownerDocument;
  let frame: HTMLIFrameElement | undefined;
  try {
    frame = documentRef.createElement('iframe');
    frame.title = '试卷打印预览';
    frame.setAttribute('aria-hidden', 'true');
    frame.tabIndex = -1;
    Object.assign(frame.style, { position: 'fixed', left: '-10000px', top: '0', width: '100vw', height: '100vh', border: '0' });
    documentRef.body.appendChild(frame);
    const frameDocument = frame.contentDocument;
    const frameWindow = frame.contentWindow;
    if (!frameDocument || !frameWindow || typeof frameWindow.print !== 'function') throw new Error('浏览器未提供隔离打印窗口。');
    frameDocument.open();
    frameDocument.write(buildIsolatedPrintHtml(root, { ...options, documentRef }));
    frameDocument.close();
    await waitForPrintStyles(frameDocument);
    frameWindow.addEventListener('afterprint', () => frame?.remove(), { once: true });
    frameWindow.focus();
    frameWindow.print();
  } catch (error) {
    frame?.remove();
    if (error instanceof Error && error.message.includes('隔离打印窗口')) throw error;
    throw new Error(`无法准备隔离打印页面：${error instanceof Error ? error.message : '浏览器打印接口不可用'}`);
  }
}

export async function attemptIsolatedPrint(selector: string, options: IsolatedPrintOptions, blockedReason?: string,
  documentRef: Document = document): Promise<string> {
  if (blockedReason) return blockedReason;
  try {
    await printIsolatedElement(documentRef.querySelector<HTMLElement>(selector), { ...options, documentRef });
    return '';
  } catch (error) {
    return error instanceof Error ? error.message : '无法准备隔离打印页面，已停止打印。';
  }
}
