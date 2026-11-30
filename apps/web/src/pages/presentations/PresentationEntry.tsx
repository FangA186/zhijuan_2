import { ArrowLeft, BookOpen, CreditCard, User } from 'lucide-react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import { readPreviewAccount } from '../../lib/authSession';
import { usePresentationMaterials } from './PresentationMaterials';
import { PresentationForm } from './PresentationForm';
import { PresentationJobPanel } from './PresentationJobPanel';
import { usePresentationCapabilities } from './usePresentationCapabilities';
import { usePresentationJob } from './usePresentationJob';
import '../conversation/workbenchTheme.css';
import '../conversation/workbenchEntry.css';
import './presentationEntry.css';
import './presentationPanels.css';

export default function PresentationEntry() {
  const attachments = usePresentationMaterials();

  const {
    capabilityState,
    capabilityError,
    recheckCapabilities,
  } = usePresentationCapabilities();

  const {
    form,
    fieldErrors,
    pendingSubmission,
    activeMeta,
    job,
    submitting,
    checkingStatus,
    downloading,
    isJobRunning,
    submitError,
    pollError,
    downloadError,
    updateField,
    submitForm,
    recoverPending,
    discardPending,
    refreshJob,
    clearActiveJob,
    downloadPptx,
  } = usePresentationJob();

  const account = readPreviewAccount();

  return (
    <div data-workbench="draft_first_v1" className="ppt-page min-h-dvh">
      <header className="wb-topbar">
        <a href="/" className="wb-brand" aria-label="知卷首页">
          <BookOpen size={23} strokeWidth={1.6} aria-hidden="true" />知卷
        </a>
        <div className="wb-top-actions">
          <a href="/pricing" className="wb-ppt-link">
            <CreditCard size={16} aria-hidden="true" />定价
          </a>
          <a href={account ? '/account' : '/login'} className="wb-auth-pill">
            <User size={15} aria-hidden="true" />
            {account ? `${account.name} · ${account.credits} 点` : '登录 / 注册'}
          </a>
          <a href="/" className="wb-ppt-link">
            <ArrowLeft size={16} aria-hidden="true" />返回首页
          </a>
          <ThemeSwitcher />
        </div>
      </header>

      <main className="ppt-main">
        <div className="wb-paper-background" aria-hidden="true" />
        <section className="ppt-hero">
          <h1 className="ppt-heading">PPT 制作</h1>
          <p className="ppt-hero-sub">
            输入主题，粘贴正文或添加参考文件与版式模板。
          </p>
        </section>

        <PresentationForm
          materialsState={attachments}
          form={form}
          fieldErrors={fieldErrors}
          capabilityState={capabilityState}
          capabilityError={capabilityError}
          submitting={submitting}
          isJobRunning={isJobRunning}
          onFieldChange={updateField}
          onSubmit={() => { if (!attachments.blocked) submitForm(attachments.references); }}
          onRecheckCapabilities={() => void recheckCapabilities()}
        />

        <PresentationJobPanel
          pendingSubmission={pendingSubmission}
          activeMeta={activeMeta}
          job={job}
          submitting={submitting}
          checkingStatus={checkingStatus}
          downloading={downloading}
          submitError={submitError}
          pollError={pollError}
          downloadError={downloadError}
          onRecoverPending={recoverPending}
          onDiscardPending={discardPending}
          onRefreshJob={refreshJob}
          onClearActiveJob={clearActiveJob}
          onDownloadPptx={downloadPptx}
        />
      </main>
    </div>
  );
}
