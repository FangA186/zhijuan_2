import type { DraftPaper, PaperNode } from '../../types/draftPaper';

const ANSWER_ONLY_RE = /^[_\-—－·.。()（）\d]+$/;

export function paragraphOwnText(el: HTMLElement): string {
  let out = '';
  const walk = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) { out += node.textContent || ''; return; }
    if (node instanceof HTMLElement && node !== el && node.tagName === 'P') return;
    for (const child of node.childNodes) walk(child);
  };
  walk(el);
  return out.trim();
}

function normalize(text: string): string {
  return text.replace(/\s+/g, '').replace(/_+/g, '_');
}

function isContinuationParagraph(el: HTMLElement, node: PaperNode | undefined): boolean {
  if (!node) return false;
  const pText = normalize(el.textContent || '');
  if (node.kind === 'answer_space' && (!pText || ANSWER_ONLY_RE.test(pText))) return true;
  if (!pText) return false;
  const nodeNorm = normalize(node.text || '');
  if (!nodeNorm) return false;
  if (nodeNorm.includes(pText)) return true;
  return pText.length >= 6 && nodeNorm.includes(pText.slice(0, 12));
}

function setNodeIds(el: HTMLElement, ids: string[], marked: HTMLElement[]) {
  const values: string[] = JSON.parse(el.dataset.annotationNodes || '[]');
  for (const id of ids) {
    if (!values.includes(id)) values.push(id);
  }
  el.dataset.annotationNodes = JSON.stringify(values);
  marked.push(el);
}

export function bindPreviewAnnotationTargets(
  root: HTMLElement,
  pages: HTMLElement[],
  paper: DraftPaper,
  enabled: boolean,
): HTMLElement[] {
  const manifest = paper.render_manifest?.content_revision === paper.content?.revision
    ? paper.render_manifest?.nodes || []
    : [];
  const bookmarkToId = new Map(manifest.map(n => [n.docx_bookmark, n.node_id]));
  const nodeById = new Map((paper.content?.nodes || []).map(n => [n.node_id, n]));
  const directMap = new Map<HTMLElement, string[]>();
  const marked: HTMLElement[] = [];

  for (const anchor of root.querySelectorAll<HTMLElement>('[id]')) {
    const id = bookmarkToId.get(anchor.id);
    const element = anchor.closest<HTMLElement>('p');
    if (!id || !element) continue;
    const list = directMap.get(element) || [];
    if (!list.includes(id)) list.push(id);
    directMap.set(element, list);
    setNodeIds(element, [id], marked);
  }

  for (const page of pages) {
    let activeIds: string[] | null = null;
    for (const p of page.querySelectorAll<HTMLElement>('p')) {
      if (p.closest('.annotation-mark')) continue;
      const direct = directMap.get(p);
      if (direct) {
        activeIds = direct;
        continue;
      }
      if (activeIds) {
        const owner = nodeById.get(activeIds[activeIds.length - 1]);
        if (isContinuationParagraph(p, owner)) {
          setNodeIds(p, activeIds, marked);
          continue;
        }
        if ((p.textContent || '').trim()) activeIds = null;
      }
      if (paragraphOwnText(p) && !p.dataset.annotationNodes) {
        p.dataset.annotationBlock = 'document';
        marked.push(p);
      }
    }
  }

  const unique = Array.from(new Set(marked));
  if (enabled) {
    for (const el of unique) {
      el.tabIndex = 0;
      el.setAttribute('role', 'button');
      el.setAttribute('aria-label', '标注：' + (paragraphOwnText(el) || '答题区域').slice(0, 80));
    }
  }
  return unique;
}

export function unbindPreviewAnnotationTargets(marked: HTMLElement[]) {
  for (const el of marked) {
    delete el.dataset.annotationNodes;
    delete el.dataset.annotationBlock;
    el.removeAttribute('tabindex');
    el.removeAttribute('role');
    el.removeAttribute('aria-label');
  }
}
