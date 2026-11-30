import { WorkbenchDialog } from './WorkbenchDialog';
import { type ReactNode } from 'react';
import { MoreHorizontal, X } from 'lucide-react';
export function DraftFlowUtilities({ open, active, onOpen, onClose, onTab, records, actions, debug }: {
  open: boolean; active: 'records'|'actions'|'debug'; onOpen: () => void; onClose: () => void;
  onTab: (tab: 'records'|'actions') => void; records: ReactNode; actions: ReactNode; debug: ReactNode;
}) {
  return <div className="draft-flow-utilities">
    <button type="button" className="draft-utilities-trigger" aria-label="操作与记录" title="操作与记录" aria-haspopup="dialog" onClick={onOpen}><MoreHorizontal size={18} /></button>
    <WorkbenchDialog open={open} close={onClose} className="draft-tool-dialog" title="操作与记录">
      <div className="draft-dialog-heading"><h2>操作与记录</h2><button type="button" aria-label="关闭操作与记录" data-dismiss><X size={20} /></button></div>
      <div className="draft-utilities-tabs"><button type="button" aria-pressed={active==='records'} onClick={() => onTab('records')}>处理记录</button>
        <button type="button" aria-pressed={active==='actions'} onClick={() => onTab('actions')}>任务操作</button></div>
      <div className="draft-utilities-content"><div hidden={active !== 'records'}>{records}</div><div hidden={active !== 'actions'}>{actions}</div>{active === 'debug' && <div>{debug}</div>}</div>
    </WorkbenchDialog>
  </div>;
}
