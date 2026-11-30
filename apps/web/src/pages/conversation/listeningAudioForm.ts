import type { ListeningScript, ListeningSpeaker, ListeningTurn } from '../../types/draftPaper';

export type RateKey = 'NARRATOR' | 'FEMALE' | 'MALE' | 'PASSAGE';

export const RATE_PRESETS: Record<string, { label: string; rates: Record<RateKey, string> }> = {
  slow_clear: { label: '慢速清晰（推荐）', rates: { NARRATOR: '-12%', FEMALE: '-20%', MALE: '-20%', PASSAGE: '-23%' } },
  slow: { label: '慢速', rates: { NARRATOR: '-18%', FEMALE: '-15%', MALE: '-17%', PASSAGE: '-18%' } },
  normal: { label: '常速', rates: { NARRATOR: '-10%', FEMALE: '-8%', MALE: '-10%', PASSAGE: '-12%' } },
  fast: { label: '较快', rates: { NARRATOR: '-2%', FEMALE: '+2%', MALE: '+0%', PASSAGE: '+0%' } },
};

export const SPEAKER_LABELS: Record<ListeningSpeaker, string> = {
  NARRATOR: '中文旁白',
  FEMALE: '英文女声',
  MALE: '英文男声',
};

export const RATE_FIELDS: Array<{ key: RateKey; label: string }> = [
  { key: 'NARRATOR', label: '中文旁白' },
  { key: 'FEMALE', label: '英文女声' },
  { key: 'MALE', label: '英文男声' },
  { key: 'PASSAGE', label: '短文慢速' },
];

export interface ItemDraft {
  label: string;
  readCount: number | null;
  turns: ListeningTurn[];
}

export interface ListeningFormState {
  rateProfile: string;
  rates: Record<RateKey, string>;
  includeTrialDialog: boolean;
  opening: string;
  closing: string;
  instructions: Record<string, string>;
  readCounts: Record<string, number>;
  itemsBySection: Record<string, ItemDraft[]>;
}

export function normalizeRatePercent(raw: string, fallback: string): string {
  const num = Number(String(raw).replace('%', '').trim());
  if (!Number.isFinite(num)) return fallback;
  const clamped = Math.max(-50, Math.min(30, Math.round(num)));
  return clamped > 0 ? `+${clamped}%` : clamped < 0 ? `${clamped}%` : '+0%';
}

export function initListeningFormState(script: ListeningScript | null | undefined, spec?: Record<string, unknown>): ListeningFormState {
  const sections = script?.sections || [];
  const cfg = (spec?.listening_config as Record<string, number> | undefined) || {};
  const defaultReads = (genre: string, fallback: number) => {
    const val = cfg[`${genre}_read_count`];
    return typeof val === 'number' && val >= 1 && val <= 5 ? val : (fallback || 2);
  };
  return {
    rateProfile: 'slow_clear',
    rates: { ...RATE_PRESETS.slow_clear.rates },
    includeTrialDialog: true,
    opening: (script?.opening || []).map(t => t.text).join('\n'),
    closing: (script?.closing || []).map(t => t.text).join('\n'),
    instructions: Object.fromEntries(sections.map(s => [String(s.order), s.instruction?.text || ''])),
    readCounts: Object.fromEntries(sections.map(s => [String(s.order), defaultReads(s.genre, s.read_count)])),
    itemsBySection: Object.fromEntries(sections.map(s => [
      String(s.order),
      (s.items || []).map(item => ({
        label: item.label || '',
        readCount: null,
        turns: (item.turns || []).map(t => ({ ...t })),
      })),
    ])),
  };
}

export function buildListeningAudioPayload(form: ListeningFormState, script: ListeningScript | null | undefined) {
  const sections = script?.sections || [];
  const narration: Record<string, unknown> = {};
  const baseOpening = (script?.opening || []).map(t => t.text).join('\n');
  if (form.opening.trim() && form.opening.trim() !== baseOpening) narration.opening = form.opening.trim();
  const baseClosing = (script?.closing || []).map(t => t.text).join('\n');
  if (form.closing.trim() && form.closing.trim() !== baseClosing) narration.closing = form.closing.trim();

  const changedInst: Record<string, string> = {};
  const readCounts: Record<string, number> = {};
  const itemTexts: Record<string, Array<{ read_count?: number; turns?: Array<{ speaker: string; text: string }> }>> = {};

  for (const s of sections) {
    const key = String(s.order);
    const inst = (form.instructions[key] || '').trim();
    if (inst && inst !== (s.instruction?.text || '')) changedInst[key] = inst;
    const rc = form.readCounts[key];
    if (typeof rc === 'number' && rc >= 1 && rc <= 5) readCounts[key] = rc;

    const draftItems = form.itemsBySection[key] || [];
    const origItems = s.items || [];
    let anyChanged = false;
    const mapped = draftItems.map((draft, idx) => {
      const orig = origItems[idx];
      const entry: { read_count?: number; turns?: Array<{ speaker: string; text: string }> } = {};
      if (draft.readCount && draft.readCount !== rc) { entry.read_count = draft.readCount; anyChanged = true; }
      const origTurns = orig?.turns || [];
      const turnsDiffer = draft.turns.length !== origTurns.length
        || draft.turns.some((t, i) => t.text.trim() !== (origTurns[i]?.text || '').trim() || t.speaker !== origTurns[i]?.speaker);
      if (turnsDiffer) {
        const cleaned = draft.turns.map(t => ({ speaker: t.speaker, text: t.text.trim() })).filter(t => t.text);
        if (cleaned.length) { entry.turns = cleaned; anyChanged = true; }
      }
      return entry;
    });
    if (anyChanged) itemTexts[key] = mapped;
  }
  if (Object.keys(changedInst).length) narration.sections = changedInst;

  const preset = RATE_PRESETS[form.rateProfile] || RATE_PRESETS.slow_clear;
  const cleanRates: Record<string, string> = {
    NARRATOR: normalizeRatePercent(form.rates.NARRATOR, preset.rates.NARRATOR),
    FEMALE: normalizeRatePercent(form.rates.FEMALE, preset.rates.FEMALE),
    MALE: normalizeRatePercent(form.rates.MALE, preset.rates.MALE),
    PASSAGE: normalizeRatePercent(form.rates.PASSAGE, preset.rates.PASSAGE),
  };

  return {
    rate_profile: form.rateProfile,
    voices: {},
    rates: cleanRates,
    include_trial_dialog: form.includeTrialDialog,
    item_first_repeat: true,
    read_counts: readCounts,
    ...(Object.keys(itemTexts).length ? { item_texts: itemTexts } : {}),
    narration,
  };
}

export function formatListeningSummary(form: ListeningFormState): string {
  const preset = RATE_PRESETS[form.rateProfile]?.label || '自定义语速';
  return `${preset} · 旁白 ${form.rates.NARRATOR} / 英文 ${form.rates.FEMALE}${form.includeTrialDialog ? ' · 含试音对话' : ''}`;
}
