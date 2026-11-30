import type { SelectedTextbook } from '../../types/curriculumSelection';
import { primaryPresets } from './primaryExamPresets';
import { middlePresets } from './middleExamPresets';
import { highPresets } from './highExamPresets';

export const examStages = ['小升初', '中考', '高考'] as const;
export type ExamStage = typeof examStages[number];
export interface PresetBook {
  id: string;
  title: string;
  leafCount: number;
  unitIds?: string[];
}
export interface ExamPreset {
  stage: ExamStage;
  subject: string;
  label: string;
  description: string;
  books: PresetBook[];
}

export const examTextbookPresets = [...primaryPresets, ...middlePresets, ...highPresets];

export function selectedExamPreset(books: SelectedTextbook[]) {
  return examTextbookPresets.find(preset => preset.books.length === books.length &&
    preset.books.every(book => {
      const selected = books.find(item => item.material_id === book.id);
      if (!selected || selected.node_ids.length !== book.leafCount) return false;
      if (!book.unitIds) return true;
      return selected.selected_units.length === book.unitIds.length &&
        book.unitIds.every(id => selected.selected_units.some(unit => unit.node_id === id && unit.selection === 'all'));
    }));
}
