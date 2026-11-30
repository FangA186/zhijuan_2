import './welcomeExamSheets.css';

function BindingMargin() {
  return (
    <div className="wb-sheet-binding">
      <span className="wb-sheet-binding-line" />
      <span className="wb-sheet-binding-text">密封线内不要答题</span>
      <span className="wb-sheet-binding-line" />
    </div>
  );
}

function ScoreTable() {
  return (
    <table className="wb-sheet-score">
      <tbody>
        <tr>
          <td>题号</td><td>一</td><td>二</td><td>三</td><td>总分</td>
        </tr>
        <tr>
          <td>得分</td><td /><td /><td /><td />
        </tr>
      </tbody>
    </table>
  );
}

function SheetHeader({ term, title }: { term?: string; title: string }) {
  return (
    <header className="wb-sheet-header">
      {term && <div className="wb-sheet-term">{term}</div>}
      <div className="wb-sheet-title">{title}</div>
      <div className="wb-sheet-meta">班级______ / 姓名______ / 学号______</div>
    </header>
  );
}

export function MathTextSheet() {
  return (
    <div className="wb-sheet-body">
      <SheetHeader term="2026学年期中测试" title="数学试卷" />
      <div className="wb-sheet-sec">一、选择题</div>
      <div className="wb-sheet-line">1. 下列各数中，属于无理数的是 (　　)</div>
      <div className="wb-sheet-opts">
        <span>A. 3.14</span><span>B. 22/7</span>
        <span>C. √5</span><span>D. √16</span>
      </div>
      <div className="wb-sheet-line">2. 若一次函数 y = 2x - 3 经过点 (m, 1)，则 m = (　　)</div>
      <div className="wb-sheet-opts">
        <span>A. 1</span><span>B. 2</span>
        <span>C. 3</span><span>D. -1</span>
      </div>
      <div className="wb-sheet-sec">二、填空题</div>
      <div className="wb-sheet-line">3. 因式分解：x² - 9 = __________。</div>
      <div className="wb-sheet-line">4. 已知 △ABC 中，∠A = 42°，∠B = 68°，则 ∠C = ______。</div>
      <div className="wb-sheet-line">5. 不等式 3x - 5 ≤ 7 的正整数解为 __________。</div>
    </div>
  );
}

export function MathGeometrySheet() {
  return (
    <div className="wb-sheet-with-binding">
      <BindingMargin />
      <div className="wb-sheet-body">
        <SheetHeader term="2026学年期中测试" title="数学试卷" />
        <div className="wb-sheet-sec">一、选择题</div>
        <div className="wb-sheet-geo-grid">
          <div className="wb-sheet-geo-item">
            <span className="wb-sheet-fig-num">1.</span>
            <svg viewBox="0 0 88 66" className="wb-sheet-svg">
              <polygon points="40,8 12,56 76,56" />
              <line x1="40" y1="8" x2="40" y2="56" strokeDasharray="3 2" />
              <polyline points="40,50 46,50 46,56" />
              <text x="38" y="6">A</text><text x="4" y="60">B</text><text x="78" y="60">C</text>
            </svg>
          </div>
          <div className="wb-sheet-geo-item">
            <span className="wb-sheet-fig-num">2.</span>
            <svg viewBox="0 0 88 66" className="wb-sheet-svg">
              <line x1="8" y1="36" x2="80" y2="36" />
              <line x1="42" y1="6" x2="42" y2="62" />
              <circle cx="42" cy="36" r="18" />
              <line x1="42" y1="36" x2="55" y2="23" />
              <text x="45" y="12">y</text><text x="74" y="45">x</text><text x="33" y="45">O</text>
            </svg>
          </div>
          <div className="wb-sheet-geo-item">
            <svg viewBox="0 0 88 58" className="wb-sheet-svg">
              <circle cx="44" cy="29" r="22" />
              <polygon points="44,7 24,38 64,38" />
              <line x1="44" y1="7" x2="44" y2="51" strokeDasharray="2.5 2" />
              <text x="42" y="6">A</text><text x="66" y="43">D</text>
            </svg>
          </div>
        </div>
        <div className="wb-sheet-sec">二、填空题</div>
        <div className="wb-sheet-line">1. 如图，△ABC 中 AD⊥BC，若 AB = 10，BD = 6，则 AD = ______。</div>
        <div className="wb-sheet-line">2. 圆 O 的半径为 5，弦长 AB = 8，则圆心距为 ______。</div>
        <div className="wb-sheet-line">3. 若抛物线顶点在原点且过 (2, 4)，解析式为 __________。</div>
      </div>
    </div>
  );
}

export function ChineseEssaySheet({ withHeader = true }: { withHeader?: boolean }) {
  return (
    <div className="wb-sheet-with-binding">
      <BindingMargin />
      <div className="wb-sheet-body">
        {withHeader && (
          <>
            <SheetHeader title="语文试卷" />
            <div className="wb-sheet-sec">一、阅读与写作，按要求完成题目。</div>
          </>
        )}
        <div className="wb-sheet-essay-box">
          {withHeader && <div className="wb-sheet-essay-label">作文格</div>}
          <div className="wb-sheet-essay-grid" />
        </div>
      </div>
    </div>
  );
}

export function EnglishPaperSheet() {
  return (
    <div className="wb-sheet-with-binding">
      <BindingMargin />
      <div className="wb-sheet-body">
        <SheetHeader title="英语试卷" />
        <ScoreTable />
        <div className="wb-sheet-sec">一、选择题</div>
        <div className="wb-sheet-opts">
          <span>A. Storm</span><span>B. Cloud</span>
          <span>C. Bright</span><span>D. Clear</span>
        </div>
        <div className="wb-sheet-sec">二、填空题</div>
        <div className="wb-sheet-line">1. She has studied English ______ five years.</div>
        <div className="wb-sheet-line">2. Look! The students ______ (read) in the hall.</div>
        <div className="wb-sheet-line">3. It is important ______ us to keep learning.</div>
        <div className="wb-sheet-line">4. The library was ______ (build) in 2018.</div>
      </div>
    </div>
  );
}

export function PhysicsPaperSheet({ withDiagram = false }: { withDiagram?: boolean }) {
  return (
    <div className="wb-sheet-with-binding">
      <BindingMargin />
      <div className="wb-sheet-body">
        <SheetHeader title="物理试卷" />
        <ScoreTable />
        <div className="wb-sheet-sec">一、选择题</div>
        {withDiagram ? (
          <div className="wb-sheet-physics-figs">
            <svg viewBox="0 0 110 54" className="wb-sheet-svg">
              <rect x="14" y="10" width="80" height="34" />
              <rect x="42" y="5" width="24" height="10" className="wb-sheet-svg-fill" />
              <circle cx="54" cy="44" r="7" className="wb-sheet-svg-fill" />
              <text x="51" y="47">A</text><text x="72" y="12">R</text>
            </svg>
            <svg viewBox="0 0 110 54" className="wb-sheet-svg">
              <line x1="14" y1="44" x2="96" y2="44" />
              <line x1="22" y1="8" x2="22" y2="44" />
              <polyline points="22,44 58,18 90,18" />
              <text x="14" y="12">v</text><text x="92" y="42">t</text><text x="14" y="51">O</text>
            </svg>
          </div>
        ) : (
          <div className="wb-sheet-line">1. 关于力和运动的关系，下列说法正确的是 (　　)</div>
        )}
        <div className="wb-sheet-sec">二、填空题</div>
        <div className="wb-sheet-line">1. 某定值电阻两端电压为 6V，电流为 0.3A，阻值为 ____ Ω。</div>
        <div className="wb-sheet-line">2. 物体在 10s 内匀速运动 50m，其速度为 ____ m/s。</div>
      </div>
    </div>
  );
}
