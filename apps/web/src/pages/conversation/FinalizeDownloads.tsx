import { CheckCircle2, Download, FileText, LoaderCircle } from 'lucide-react';
import { api } from '../../lib/api';
import { type finalizeState } from './finalizeState';
import { ListeningAudioPanel } from './ListeningAudioPanel';

export function FinalizeDownloads({ state }: { state: ReturnType<typeof finalizeState> }) {
  const ready = state.artifacts.filter(a => a.status === 'READY' && a.download_url).length;
  return <>
    <div className="final-file-list">{state.fileGroups.map(group => <div className="final-file-group" key={group.prefix}>
      <div><FileText size={17} /><strong>{group.name}</strong></div><div className="final-file-formats">
        {['docx','pdf'].map(format => {
          const item = state.artifacts.find(a => a.kind === `${group.prefix}_${format}`), label = format === 'docx' ? 'Word' : 'PDF';
          return item?.status === 'READY' && item.download_url ? <a key={format} href={api.resolveTemplateUrl(item.download_url)} download aria-label={`下载${group.name} ${label}`}><Download size={13} />{label}</a>
            : <span key={format} title={item?.error || (item?.status === 'STALE' ? '当前文件已过期' : '文件生成后可下载')}>{label} · {item?.status === 'FAILED' ? '失败' : item?.status === 'STALE' ? '已过期' : item ? '生成中' : '待生成'}</span>;
        })}</div>
      {state.artifacts.filter(a => a.kind.startsWith(group.prefix) && a.error).map(a => <p role="alert" className="final-file-error" key={a.artifact_id}>{a.error}</p>)}
    </div>)}</div>
    {state.building && <p className="final-file-progress" role="status"><LoaderCircle size={16} className="final-spin" />已完成 {ready}/{state.finalKinds.length} 份，可先下载已完成的文件。</p>}
    {state.allReady && <p className="final-file-success" role="status"><CheckCircle2 size={17} />{state.finalKinds.length} 份文件均已生成，可以下载。</p>}
  </>;
}

export function FinalizeFiles({state,draft,snapshot}: {state: ReturnType<typeof finalizeState>; draft: ReturnType<typeof import('./useDraftPaper').useDraftPaper>; snapshot: import('../../types/conversation').WorkbenchSnapshot}) {
  const confirmation = state.confirmation;
  if (!confirmation) return null;
  const missingKinds = state.finalKinds.filter(kind => !state.artifacts.some(a => a.kind === kind && a.status === 'READY' && a.download_url));
  return <section className="wb-final-files">
    <p>当前确认版本 · 内容 v{confirmation.content_revision} · {confirmation.scoring_not_applicable ? '无分值练习卷' : '评分 v' + confirmation.scoring_revision}</p>
    {draft.readOnly && <p role="status">只读视图可下载已就绪文件；生成其余文件需切换到教师视图。</p>}
    <FinalizeDownloads state={state}/>
    {draft.paper?.content?.listening && <ListeningAudioPanel snapshot={snapshot} paper={draft.paper} onRefresh={draft.refresh}/>}
    {!state.allReady && <><p>{state.separateAnswerSheet
      ? '生成参考答案与评分标准，以及按上传答题卡模板排版时会调用 AI。'
      : '生成参考答案与评分标准时会调用 AI。'}已就绪的文件可以单独下载。</p>
      <button className="final-primary" disabled={draft.readOnly || draft.busy || state.building}
        onClick={()=>void draft.build(missingKinds,confirmation.confirmation_id)}>{state.building ? '文件正在生成…' : state.artifacts.length ? '生成未完成的文件' : '生成定稿文件'}</button></>}
  </section>;
}
