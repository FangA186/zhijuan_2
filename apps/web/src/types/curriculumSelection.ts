import type { TextbookSummary } from './spec';
export interface SelectedDirectoryNode {
  node_id: string; scoped_id: string; title: string; selection: 'all' | 'partial'; children: SelectedDirectoryNode[];
}
export interface SelectedTextbook {
  material_id: string; title: string; dims: TextbookSummary['dims']; catalogue_hash: string;
  node_ids: string[]; selected_units: SelectedDirectoryNode[];
}
export interface CurriculumSelection {
  schema_version: 1; textbooks: SelectedTextbook[]; selection_hash: string;
  allowed_leaf_ids: string[];
  catalogue: Record<string,{id:string;title:string;material_id:string;material_title:string;children:string[];parents:string[]}>;
}
export interface TextbookScopeRequest { material_id: string; node_ids: string[]; catalogue_hash?: string }
