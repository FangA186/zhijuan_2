import { ArrowLeft, BookOpen, CreditCard, History, Presentation, RefreshCw, User } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import { syncTeacherSession } from '../../lib/apiAuth';
import { readPreviewAccount } from '../../lib/authSession';
import type { useConversation } from './useConversation';
import { workbenchStatus } from './workbenchStatus';
import { executionWorking } from './executionProgressState';

export function WorkbenchTopbar({ state, homepage, onHistory }: {
  state: ReturnType<typeof useConversation>; homepage: boolean; onHistory: () => void;
}) {
  const { snapshot, busy } = state;
  const status = workbenchStatus(snapshot);
  const working = executionWorking(snapshot, busy);
  const title = snapshot?.title || '新建试卷';
  const [account, setAccount] = useState(() => readPreviewAccount());
  useEffect(() => { void syncTeacherSession().then(setAccount); }, []);
  return <header className="wb-topbar">
    {homepage ? (
      <div className="wb-brand"><BookOpen size={23} strokeWidth={1.6} aria-hidden="true" /><span>知卷</span></div>
    ) : (
      <a href="/" className="wb-brand" aria-label="返回知卷首页" title="返回首页">
        <BookOpen size={23} strokeWidth={1.6} aria-hidden="true" /><span>知卷</span>
      </a>
    )}
    {!homepage && <div className="wb-session-title"><h1 title={title}>{title}</h1>
      {snapshot?.task && snapshot.task.status !== 'COMPLETED' && <span role="status" className="wb-session-state" title={status.title}>
        <i aria-hidden="true" className={working ? 'is-working' : ''} />{status.title}
      </span>}
    </div>}
    <div className="wb-top-actions">
      {homepage ? <>
        <a className="wb-ppt-link" href="/ppt"><Presentation size={17} aria-hidden="true" />PPT 制作</a>
        <a className="wb-ppt-link" href="/pricing"><CreditCard size={16} aria-hidden="true" />定价</a>
        <a className="wb-auth-pill" href={account ? '/account' : '/login'}>
          <User size={15} aria-hidden="true" />
          {account ? `${account.name} · ${account.credits} 点` : '登录 / 注册'}
        </a>
      </> : <>
        <button type="button" className="wb-icon-button" aria-label="历史试卷" title="历史试卷" onClick={onHistory}><History size={19} /></button>
        <button type="button" className="wb-icon-button" aria-label="重新读取工作台状态" title="刷新状态，不重发任务" disabled={busy}
          onClick={() => void state.load()}><RefreshCw size={17} className={busy ? 'animate-spin' : ''} /></button>
        <a className="wb-ppt-link" href={account ? '/account' : '/pricing'}><CreditCard size={16} aria-hidden="true" />{account ? `${account.credits} 点` : '定价'}</a>
        <a className="wb-ppt-link" href="/"><ArrowLeft size={16} aria-hidden="true" />返回首页</a>
      </>}
      <ThemeSwitcher />
    </div>
  </header>;
}
