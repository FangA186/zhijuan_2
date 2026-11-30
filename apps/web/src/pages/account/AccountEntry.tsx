import { ArrowLeft, BookOpen, Coins, CreditCard, FileText, Plus, Presentation, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import {
  clearPreviewAccount,
  createDemoPreviewAccount,
  readPreviewAccount,
  savePreviewAccount,
  type PreviewAccount,
} from '../../lib/authSession';
import { AccountHeaderCard } from './AccountHeaderCard';
import { AccountCreditsList, AccountPapersList, AccountPptsList } from './AccountWorkLists';
import { SAMPLE_USAGE_LOGS } from './accountData';
import { useAccountContent } from './useAccountContent';
import '../conversation/workbenchTheme.css';
import '../conversation/workbenchEntry.css';
import './accountPage.css';

type AccountTab = 'papers' | 'ppts' | 'credits';

export default function AccountEntry() {
  const [account, setAccount] = useState<PreviewAccount | null>(() => readPreviewAccount());
  const [tab, setTab] = useState<AccountTab>('papers');
  const [query, setQuery] = useState('');
  const { papers, ppts, usingSamplePapers, usingSamplePpts } = useAccountContent();

  const needle = query.trim().toLocaleLowerCase();
  const filteredPapers = papers.filter((p) => !needle
    || p.title.toLocaleLowerCase().includes(needle)
    || p.meta.toLocaleLowerCase().includes(needle));
  const filteredPpts = ppts.filter((p) => !needle
    || p.topic.toLocaleLowerCase().includes(needle)
    || p.subtitle.toLocaleLowerCase().includes(needle));

  const creditLogs = useMemo(() => {
    const own = account?.creditLogs || [];
    return [...own, ...SAMPLE_USAGE_LOGS];
  }, [account]);

  const handleSignOut = () => {
    clearPreviewAccount();
    setAccount(null);
  };

  const handlePreviewSignIn = () => {
    setAccount(savePreviewAccount(createDemoPreviewAccount()));
  };

  return (
    <div data-workbench="draft_first_v1" className="acc-page min-h-dvh">
      <header className="wb-topbar">
        <a href="/" className="wb-brand" aria-label="返回知卷首页">
          <BookOpen size={23} strokeWidth={1.6} aria-hidden="true" />
          <span>知卷</span>
        </a>
        <div className="wb-top-actions">
          <a className="wb-ppt-link" href="/ppt">
            <Presentation size={17} aria-hidden="true" />PPT 制作
          </a>
          <a className="wb-ppt-link" href="/pricing">
            <CreditCard size={16} aria-hidden="true" />定价
          </a>
          <a className="wb-ppt-link" href="/">
            <ArrowLeft size={16} aria-hidden="true" />返回首页
          </a>
          <ThemeSwitcher />
        </div>
      </header>

      <main className="acc-main">
        <div className="wb-paper-background" aria-hidden="true" />
        <div className="acc-container">
          {!account ? (
            <section className="acc-guest-card">
              <h1>个人中心</h1>
              <p>登录后可查看剩余知卷点、历史出过的试卷以及制作过的 PPT 课件。</p>
              <div className="acc-guest-actions">
                <a href="/login" className="acc-primary-btn">前往登录 / 注册</a>
                <button type="button" className="acc-secondary-btn" onClick={handlePreviewSignIn}>
                  使用演示教师账号预览
                </button>
              </div>
            </section>
          ) : (
            <>
              <AccountHeaderCard
                account={account}
                paperCount={papers.length}
                pptCount={ppts.length}
                onSignOut={handleSignOut}
                onOpenCreditsTab={() => setTab('credits')}
              />

              <section className="acc-workspace" aria-label="我的内容与点数明细">
                <div className="acc-toolbar">
                  <div className="acc-tabs" role="tablist" aria-label="内容分类">
                    <button type="button" role="tab" aria-selected={tab === 'papers'}
                      className={tab === 'papers' ? 'is-active' : ''} onClick={() => setTab('papers')}>
                      <FileText size={15} aria-hidden="true" />
                      出过的试卷
                      <span className="acc-tab-count">{papers.length}</span>
                    </button>
                    <button type="button" role="tab" aria-selected={tab === 'ppts'}
                      className={tab === 'ppts' ? 'is-active' : ''} onClick={() => setTab('ppts')}>
                      <Presentation size={15} aria-hidden="true" />
                      制作过的 PPT
                      <span className="acc-tab-count">{ppts.length}</span>
                    </button>
                    <button type="button" role="tab" aria-selected={tab === 'credits'}
                      className={tab === 'credits' ? 'is-active' : ''} onClick={() => setTab('credits')}>
                      <Coins size={15} aria-hidden="true" />
                      点数变动
                    </button>
                  </div>

                  <div className="acc-toolbar-right">
                    {((tab === 'papers' && usingSamplePapers) || (tab === 'ppts' && usingSamplePpts)) && (
                      <span className="acc-sample-pill">样例预览</span>
                    )}
                    {tab !== 'credits' && (
                      <label className="acc-search">
                        <Search size={14} aria-hidden="true" />
                        <input
                          type="text"
                          value={query}
                          onChange={(e) => setQuery(e.target.value)}
                          placeholder={tab === 'papers' ? '搜索试卷标题或学科' : '搜索 PPT 主题'}
                          aria-label="搜索记录"
                        />
                      </label>
                    )}
                    <a href={tab === 'ppts' ? '/ppt' : '/'} className="acc-create-btn">
                      <Plus size={15} aria-hidden="true" />
                      {tab === 'ppts' ? '新建 PPT' : '新建试卷'}
                    </a>
                  </div>
                </div>

                {tab === 'papers' && <AccountPapersList items={filteredPapers} query={query} />}
                {tab === 'ppts' && <AccountPptsList items={filteredPpts} query={query} />}
                {tab === 'credits' && <AccountCreditsList logs={creditLogs} />}
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
