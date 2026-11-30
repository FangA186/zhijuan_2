export interface RevisionFile { id: string; purpose: 'template' | 'supplementary'; material_text: string }
export interface InputRevision { id: string; status: 'DRAFT' | 'APPLIED'; message_id: string; text: string; files: RevisionFile[] }
export interface WorkbenchControls {
  can_return_to_materials?: boolean;
  can_archive_reconciling?: boolean;
  can_interrupt: boolean; interrupt_reason: string; pending: boolean;
  can_edit: boolean; edit_reason: string; revision?: InputRevision | null;
  interruption?: { status: string; requested_at: string } | null;
}
