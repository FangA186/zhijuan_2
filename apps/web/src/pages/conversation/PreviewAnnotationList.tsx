import type { PreviewAnnotations } from './usePreviewAnnotations';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
export function PreviewAnnotationList({annotations:a, disabled}:{annotations:PreviewAnnotations;disabled:boolean}) {
  if (!a.notes.length) return <p className="annotation-empty">请在新卷上点击或框选要修改的位置。</p>;
  return <section className="annotation-list" aria-label="试卷批注列表">
    <div className="annotation-list-heading"><strong>{a.notes.length} 条批注</strong><button type="button" disabled={disabled} onClick={a.clear}>清空批注</button></div>
    {a.notes.map((n,i)=>{
      const stale=n.revision!==a.revision || n.source!==a.source;
      return <article key={n.id} className={a.active===n.id?'annotation-item is-active':'annotation-item'}>
        <header><button type="button" onClick={()=>a.setActive(n.id)} aria-label={`定位批注${i+1}`}>批注 {i+1} · 预览页 {n.page}</button>
          <button type="button" disabled={disabled} onClick={()=>a.remove(n.id)} aria-label={`删除批注${i+1}`}>删除</button></header>
        {n.quote && <blockquote>{n.quote}</blockquote>}
        {stale && <p role="alert">预览或内容版本已变化，请删除这条旧批注后重新标注。</p>}
        {!n.nodeIds.length && !stale && <p>此处未绑定题目。若是卷头、页脚或空白区域，请明确选择“整卷版式”；修改题目请重新框选正文。</p>}
        <label>修改范围<WorkbenchSelect ariaLabel={`批注${i+1}修改范围`} disabled={disabled||stale} value={n.scope} compact
          options={[{ value: 'content', label: '仅标注内容' }, { value: 'document', label: '整卷版式（含卷头、页脚）' }]}
          onChange={value=>a.update(n.id,{scope:value as 'content'|'document'})} /></label>
        <label htmlFor={'annotation-comment-'+n.id}>批注 {i+1} 的修改要求</label>
        <textarea id={'annotation-comment-'+n.id} disabled={disabled||stale} maxLength={1000} rows={2} value={n.comment}
          onChange={e=>a.update(n.id,{comment:e.target.value})} placeholder="例如：这里的三个选项排在同一行" />
      </article>;
    })}
    {a.request.blocked && <p role="status">请补全每条批注，并重新标注已过期或未定位的内容。</p>}
    {a.storageError && <p role="alert">{a.storageError}</p>}
  </section>;
}
