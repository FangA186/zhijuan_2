const filters = ['stage', 'subject', 'edition', 'grade', 'term', 'purpose'];
let papers = [];
let selectedId = null;
let selectedPage = 0;

function node(tag, className = '', content = '') {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (content) element.textContent = String(content);
  return element;
}

function populateFilters() {
  for (const key of filters) {
    const select = document.getElementById(key);
    select.replaceChildren(new Option('全部', ''));
    const values = [...new Set(papers.map(paper => paper[key]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'zh-CN'));
    for (const value of values) select.add(new Option(value, value));
  }
}

function matchingPapers() {
  const query = document.getElementById('search').value.trim().toLocaleLowerCase();
  return papers.filter(paper => filters.every(key => {
    const value = document.getElementById(key).value;
    return !value || paper[key] === value;
  }) && (!query || [paper.title, paper.region, paper.publisher, paper.year, paper.materialId]
    .some(value => String(value || '').toLocaleLowerCase().includes(query))));
}

function renderCards() {
  const visible = matchingPapers();
  document.getElementById('result-count').textContent = `${visible.length} 份`;
  if (!visible.some(paper => paper.id === selectedId)) selectedId = visible[0]?.id || null;
  const container = document.getElementById('cards');
  container.replaceChildren();
  if (!visible.length) container.append(node('p', 'empty', papers.length ? '没有符合筛选条件的试卷。' : '资料库暂无试卷。采集文件和目录建立后，刷新页面即可查看。'));
  for (const paper of visible) {
    const button = node('button', `card${paper.id === selectedId ? ' active' : ''}`);
    button.type = 'button';
    button.setAttribute('aria-pressed', String(paper.id === selectedId));
    button.append(node('span', 'card-title', paper.title));
    button.append(node('span', 'card-meta', `${paper.stage} · ${paper.subject} · ${paper.edition} · ${paper.grade} · ${paper.term}`));
    button.append(node('span', 'card-meta', `${paper.purpose} · ${paper.region} · ${paper.year} · ${paper.files.length ? '原卷已保存' : '仅来源记录'}`));
    button.addEventListener('click', () => {
      selectedId = paper.id;
      selectedPage = 0;
      renderCards();
      if (matchMedia('(max-width: 730px)').matches) document.querySelector('.detail').scrollIntoView({ behavior: 'smooth' });
    });
    container.append(button);
  }
  renderDetail();
}

function fact(label, value) {
  const item = node('div', 'fact');
  item.append(node('dt', '', label), node('dd', '', value || '待核对'));
  return item;
}

function link(label, href, primary = false) {
  const anchor = node('a', `action ${primary ? 'primary' : 'secondary'}`, label);
  anchor.href = href;
  anchor.target = '_blank';
  anchor.rel = 'noopener noreferrer';
  return anchor;
}

function renderDetail() {
  const paper = papers.find(item => item.id === selectedId);
  const details = document.getElementById('paper-detail');
  const preview = document.getElementById('preview');
  details.replaceChildren();
  preview.replaceChildren();
  document.getElementById('file-status').textContent = paper ? (paper.files.length ? `${paper.files.length} 个文件` : '文件未保存') : '';
  if (!paper) {
    details.append(node('p', 'empty', papers.length ? '选择或调整筛选条件以查看试卷。' : '暂无可展示的试卷。'));
    return;
  }
  details.append(node('h3', '', paper.title), node('p', 'subline', `${paper.stage} / ${paper.subject} / ${paper.edition} / ${paper.grade} / ${paper.term}`));
  const badgeRow = node('div');
  badgeRow.append(node('span', 'badge', paper.purpose));
  badgeRow.append(node('span', 'badge', paper.newEdition === true ? '新教材' : paper.newEdition === false ? '原版／旧版' : '版本待核对'));
  badgeRow.append(node('span', `badge${paper.files.length ? '' : ' missing'}`, paper.files.length ? '原卷已保存' : '文件未保存'));
  details.append(badgeRow);
  const facts = node('dl', 'facts');
  facts.append(fact('地区', paper.region), fact('学年', paper.year), fact('页数', paper.pages ? `${paper.pages} 页` : ''),
    fact('来源', paper.publisher), fact('核对结果', paper.status), fact('教材 ID', paper.materialId));
  details.append(facts);
  const actions = node('div', 'actions');
  if (paper.files.length) actions.append(link(paper.files[0].type === '.docx' || paper.files[0].type === '.doc' ? '下载 Word 原卷' : '打开原卷', paper.files[0].url, true));
  if (/^https?:\/\//i.test(paper.sourceUrl)) actions.append(link('查看来源网页', paper.sourceUrl));
  details.append(actions);
  if (!paper.files.length) {
    preview.append(node('p', 'empty', '目录有来源记录，但本地没有可预览的完整试卷文件。'));
    return;
  }
  const file = paper.files[Math.min(selectedPage, paper.files.length - 1)];
  if (file.type === '.pdf') {
    const frame = node('iframe');
    frame.src = file.url;
    frame.title = `${paper.title} PDF 预览`;
    preview.append(frame, node('p', 'empty pdf-mobile-note', '手机浏览器请点击“打开原卷”查看 PDF。'));
  } else if (['.png', '.jpg', '.jpeg', '.webp'].includes(file.type)) {
    if (paper.files.length > 1) {
      const tabs = node('div', 'page-tabs');
      paper.files.forEach((item, index) => {
        const button = node('button', index === selectedPage ? 'active' : '', `第 ${index + 1} 页`);
        button.type = 'button';
        button.addEventListener('click', () => { selectedPage = index; renderDetail(); });
        tabs.append(button);
      });
      preview.append(tabs);
    }
    const image = node('img');
    image.src = file.url;
    image.alt = `${paper.title} 第 ${selectedPage + 1} 页`;
    preview.append(image);
  } else {
    preview.append(node('p', 'empty', '浏览器不支持直接预览 Word。点击“下载 Word 原卷”在本机打开。'));
  }
}

async function loadPapers() {
  try {
    const response = await fetch('/api/papers', { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    papers = (await response.json()).papers;
    document.getElementById('counter').textContent = `${papers.length} 份记录 · ${papers.filter(p => p.files.length).length} 份有原卷`;
    populateFilters();
    renderCards();
  } catch (error) {
    document.getElementById('counter').textContent = '读取失败';
    document.getElementById('cards').replaceChildren(node('p', 'empty', `无法读取资料目录：${error.message}`));
  }
}

for (const key of filters) document.getElementById(key).addEventListener('change', renderCards);
document.getElementById('search').addEventListener('input', renderCards);
loadPapers();
