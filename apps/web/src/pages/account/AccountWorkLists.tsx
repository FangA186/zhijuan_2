import { ArrowUpRight, Download, FileText, Presentation } from 'lucide-react';
import type { CreditLogEntry } from '../../lib/authSession';
import type { AccountPaperItem, AccountPptItem } from './accountData';

export function AccountPapersList({ items, query }: { items: AccountPaperItem[]; query: string }) {
  if (!items.length) {
    return (
      <div className="acc-empty">
        <FileText size={24} aria-hidden="true" />
        <p>{query ? '没有找到匹配的试卷记录' : '还没有出过的试卷'}</p>
        <a href="/" className="acc-secondary-btn">前往新建试卷</a>
      </div>
    );
  }

  return (
    <ul className="acc-paper-list">
      {items.map((paper) => (
        <li key={paper.id} className="acc-paper-row">
          <div className="acc-paper-icon" aria-hidden="true">
            <FileText size={18} strokeWidth={1.7} />
          </div>
          <div className="acc-paper-body">
            <div className="acc-paper-title-line">
              <strong>{paper.title}</strong>
              <span className={`acc-status-pill is-${paper.statusTone}`}>{paper.statusLabel}</span>
            </div>
            <p className="acc-paper-meta">{paper.meta}</p>
          </div>
          <div className="acc-paper-side">
            <span className="acc-time">{paper.updatedAt}</span>
            <span className="acc-cost-chip">消耗 {paper.creditsCost} 点</span>
            <a href={paper.href} className="acc-row-action">
              打开试卷
              <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function AccountPptsList({ items, query }: { items: AccountPptItem[]; query: string }) {
  if (!items.length) {
    return (
      <div className="acc-empty">
        <Presentation size={24} aria-hidden="true" />
        <p>{query ? '没有找到匹配的 PPT 记录' : '还没有制作过的 PPT'}</p>
        <a href="/ppt" className="acc-secondary-btn">前往制作 PPT</a>
      </div>
    );
  }

  return (
    <div className="acc-ppt-grid">
      {items.map((ppt) => (
        <article key={ppt.id} className="acc-ppt-card">
          <div className="acc-ppt-thumb" aria-hidden="true">
            <div className="acc-ppt-thumb-slide">
              <span className="acc-ppt-thumb-tag">{ppt.slideCount} 页</span>
              <span className="acc-ppt-thumb-line is-title" />
              <span className="acc-ppt-thumb-line is-short" />
              <div className="acc-ppt-thumb-cols">
                <span />
                <span />
              </div>
            </div>
          </div>

          <div className="acc-ppt-content">
            <div className="acc-ppt-head">
              <span className={`acc-status-pill is-${ppt.statusTone}`}>{ppt.statusLabel}</span>
              <span className="acc-time">{ppt.updatedAt}</span>
            </div>
            <h3>{ppt.topic}</h3>
            <p className="acc-ppt-sub">{ppt.subtitle}</p>
            <div className="acc-ppt-foot">
              <span className="acc-cost-chip">消耗 {ppt.creditsCost} 点</span>
              <div className="acc-ppt-actions">
                {ppt.downloadUrl && (
                  <a href={ppt.downloadUrl} className="acc-row-action">
                    <Download size={13} aria-hidden="true" />
                    下载
                  </a>
                )}
                <a href={ppt.href} className="acc-row-action">
                  打开工作台
                  <ArrowUpRight size={14} aria-hidden="true" />
                </a>
              </div>
            </div>
          </div>
        </article>
      ))}
    </div>
  );
}

export function AccountCreditsList({ logs }: { logs: CreditLogEntry[] }) {
  if (!logs.length) {
    return (
      <div className="acc-empty">
        <p>暂无点数变动记录</p>
      </div>
    );
  }

  return (
    <div className="acc-ledger-wrap">
      <table className="acc-ledger-table">
        <thead>
          <tr>
            <th>变动项目</th>
            <th>关联内容</th>
            <th>时间</th>
            <th className="is-right">点数变动</th>
          </tr>
        </thead>
        <tbody>
          {logs.map((entry) => (
            <tr key={entry.id}>
              <td className="acc-ledger-title">{entry.title}</td>
              <td className="acc-ledger-detail">{entry.detail}</td>
              <td className="acc-time">{entry.createdAt}</td>
              <td className="is-right">
                <span className={`acc-delta ${entry.delta >= 0 ? 'is-plus' : 'is-minus'}`}>
                  {entry.delta >= 0 ? `+${entry.delta}` : entry.delta} 点
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
