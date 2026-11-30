/** Word's linked styles are UI counterparts, not an extra inheritance layer. */
export interface PreviewStyle {
  linked?: string | null;
  target?: string;
  cssName?: string;
  styles?: { target?: string; values?: Record<string, string> }[];
}
interface PreviewPackage {
  themePart?: { theme?: { colorScheme?: { colors?: Record<string, string> } } };
  documentPart?: { _xmlDocument?: Document };
  parts?: { _xmlDocument?: Document; parseXml?: (root: Element) => void }[];
}
export function resolvePreviewThemeColors(document: PreviewPackage) {
  const colors = document.themePart?.theme?.colorScheme?.colors || {};
  const word = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
  const aliases: Record<string, string> = { dark1:'dk1', light1:'lt1', dark2:'dk2', light2:'lt2',
    text1:'dk1', background1:'lt1', text2:'dk2', background2:'lt2', hyperlink:'hlink', followedHyperlink:'folHlink' };
  // docx-preview 0.4.1 reads the cached w:val ahead of w:themeColor.
  // Resolve unmodified theme colors in its private in-memory XML, not the file.
  // Keep the stored fallback for tinted/shaded colors; do not invent transforms.
  for (const part of document.parts || []) {
    const root = part._xmlDocument?.documentElement;
    if (!root || !part.parseXml) continue;
    let changed = false;
    for (const color of root.getElementsByTagNameNS(word, 'color')) {
      const theme = color.getAttributeNS(word, 'themeColor');
      const value = theme && colors[aliases[theme] || theme];
      if (!value || !/^[0-9a-f]{6}$/i.test(value) || color.hasAttributeNS(word, 'themeTint') || color.hasAttributeNS(word, 'themeShade')) continue;
      color.setAttributeNS(word, 'w:val', value); changed = true;
    }
    if (changed) part.parseXml(root);
  }
}
export function detachLinkedPreviewStyles(styles: PreviewStyle[]) {
  // Change the parsed preview model only; original OOXML and downloads stay intact.
  for (const style of styles) style.linked = null;
}
export function applyExplicitCharacterColors(root: HTMLElement, styles: PreviewStyle[]) {
  for (const style of styles) {
    if (style.target !== 'span' || !style.cssName) continue;
    const color = style.styles?.find(s => s.target === 'span' && s.values?.color)?.values?.color;
    if (!color) continue;
    for (const element of root.querySelectorAll<HTMLElement>(`span.${CSS.escape(style.cssName)}`)) {
      // An explicitly applied character style outranks paragraph style CSS;
      // direct run formatting, including automatic color, still wins.
      if (!element.style.color) element.style.color = color;
    }
  }
}

/** Merge continuous OOXML sections (w:type="continuous") onto the same preview page card. */
export function mergeContinuousPreviewSections(root: HTMLElement, document: PreviewPackage) {
  const word = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main';
  const body = document.documentPart?._xmlDocument?.getElementsByTagNameNS(word, 'body')?.[0];
  if (!body) return;
  const ooxmlSections: { continuous: boolean; breaks: number }[] = [];
  let breaks = 0;
  for (const child of Array.from(body.children)) {
    if (child.localName === 'sectPr') {
      const typeVal = child.getElementsByTagNameNS(word, 'type')[0]?.getAttributeNS(word, 'val') || '';
      ooxmlSections.push({ continuous: typeVal === 'continuous', breaks });
      breaks = 0;
      continue;
    }
    for (const br of Array.from(child.getElementsByTagNameNS(word, 'br'))) {
      if (br.getAttributeNS(word, 'type') === 'page') breaks += 1;
    }
    const pSect = child.localName === 'p' ? child.getElementsByTagNameNS(word, 'sectPr')[0] : undefined;
    if (pSect) {
      const typeVal = pSect.getElementsByTagNameNS(word, 'type')[0]?.getAttributeNS(word, 'val') || '';
      ooxmlSections.push({ continuous: typeVal === 'continuous', breaks });
      breaks = 0;
    }
  }
  const pages = Array.from(root.querySelectorAll<HTMLElement>('section.final-doc'));
  if (ooxmlSections.length < 2 || pages.length < 2) return;
  let cursor = 0;
  const sectionRanges: { continuous: boolean; start: number; end: number }[] = [];
  for (const info of ooxmlSections) {
    const span = 1 + info.breaks;
    sectionRanges.push({ continuous: info.continuous, start: cursor, end: cursor + span - 1 });
    cursor += span;
  }
  if (cursor !== pages.length) return;
  const targetFor: HTMLElement[] = [...pages];
  for (let i = 1; i < sectionRanges.length; i += 1) {
    if (!sectionRanges[i].continuous) continue;
    const prevPage = targetFor[sectionRanges[i - 1].end];
    const currPage = pages[sectionRanges[i].start];
    if (!prevPage || !currPage || prevPage === currPage) continue;
    for (const prevArticle of Array.from(prevPage.querySelectorAll<HTMLElement>(':scope > article'))) {
      prevArticle.style.marginBottom = '0';
    }
    const prevFooter = prevPage.querySelector<HTMLElement>(':scope > footer');
    for (const article of Array.from(currPage.querySelectorAll<HTMLElement>(':scope > article'))) {
      if (prevFooter) prevPage.insertBefore(article, prevFooter);
      else prevPage.appendChild(article);
    }
    if (!prevFooter) {
      const currFooter = currPage.querySelector<HTMLElement>(':scope > footer');
      if (currFooter) prevPage.appendChild(currFooter);
    }
    currPage.remove();
    targetFor[sectionRanges[i].start] = prevPage;
    if (sectionRanges[i].start === sectionRanges[i].end) targetFor[sectionRanges[i].end] = prevPage;
  }
}
