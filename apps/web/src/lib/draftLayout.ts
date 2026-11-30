export type DraftLayoutStatus = 'READY' | 'PARTIAL' | 'NOT_DETERMINED' | 'STANDARD_SELECTED' | 'NATIVE_UNSUPPORTED' | 'UNKNOWN' | 'UNSUPPORTED' | 'READ_FAILED';

export interface DraftLayoutSection {
  index: number;
  page_size_mm: { width: number; height: number } | null;
  orientation: 'portrait' | 'landscape' | null;
  native_columns: number | null;
  margins_pt: Record<string, number> | null;
}

export interface DraftLayoutProfile {
  schema_version: 1;
  strategy: 'reference_major_layout_v1' | 'reference_pdf_major_v1' | 'standard_draft_v1';
  status: DraftLayoutStatus;
  revision?: number;
  source: Record<string, unknown>;
  sections: DraftLayoutSection[];
  tables: { index: number; grid_columns: number | null; rows: number; merged_cells: boolean }[];
  textboxes_count: number;
  fonts: { referenced: string[]; needs_substitution: string[]; aliased?: Record<string, string[]> };
  unknown_fields: { field: string; reason: string }[];
  layout_hash: string;
  created_at: string;
}

export interface DraftLayoutPreferences {
  source: 'standard_draft_v1' | 'reference_pdf_major_v1' | 'reference_major_layout_v1';
  paper_size: 'A4' | 'A3' | null;
  columns: number | null;
  layout_status?: DraftLayoutStatus;
  layout_profile?: DraftLayoutProfile;
  binding_hash?: string;
  font_profile_version?: string;
  reference_notes?: string[];
}

export interface DraftLayoutSummary {
  label: string;
  status: DraftLayoutStatus;
  detail?: string;
  pending?: string[];
}

export function draftLayoutSummary(spec: Record<string, unknown> | null | undefined): DraftLayoutSummary {
  const prefs = (spec as { layout_preferences?: DraftLayoutPreferences } | null)?.layout_preferences;
  if (!prefs) return { label: '标准排版预览', status: 'UNKNOWN' };
  const profile = prefs.layout_profile;
  if (prefs.source !== 'standard_draft_v1' && profile) {
    const first = profile.sections?.[0];
    const orientation = first?.orientation === 'landscape' ? '横向' : first?.orientation === 'portrait' ? '纵向' : '';
    const cols = first?.native_columns ? `${first.native_columns} 栏` : '';
    const parts = [sizeLabel(first), profile.tables?.length ? `${profile.tables.length} 表` : '',
      prefs.font_profile_version === 'source-font-names-v3' ? 'Word 字体：保留原卷声明' : prefs.font_profile_version === 'source-songti-kaiti-v2' ? '旧版字体：宋体-简 / 楷体-简（已替换）' : prefs.font_profile_version ? '字体：Songti SC / Arial' : profile.fonts?.needs_substitution?.length ? `需替换字体：${profile.fonts.needs_substitution.join('、')}` : '']
      .filter(Boolean);
    return {
      label: [prefs.binding_hash ? '参考卷版式' : '参考卷版式来源', orientation, cols].filter(Boolean).join(' · ') || '参考卷版式',
      status: prefs.layout_status ?? profile.status,
      detail: parts.join(' · ') || undefined,
      pending: [...(prefs.binding_hash ? [] : ['来源已读取，内容绑定与原版式文件尚待验证']), ...(profile.unknown_fields || []).slice(0, 3).map(item => item.reason)],
    };
  }
  const label = prefs.source === 'reference_major_layout_v1' ? '参考版式待处理'
    : prefs.layout_status === 'STANDARD_SELECTED' ? '标准排版' : '标准排版预览';
  return { label, status: prefs.layout_status ?? 'UNKNOWN', pending: prefs.reference_notes };
}

function sizeLabel(section?: DraftLayoutSection): string {
  const size = section?.page_size_mm;
  if (!size?.width || !size?.height) return '';
  return `${size.width.toFixed(0)}×${size.height.toFixed(0)}mm`;
}
