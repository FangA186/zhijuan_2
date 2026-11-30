import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';

const listening = {
  schema_version: 1,
  sections: [{
    order: 1, genre: 'dialogue', title: '第一节 听对话',
    instruction: { speaker: 'NARRATOR', text: '第一节，听对话。' },
    read_count: 2,
    items: [{
      label: '第一段对话',
      turns: [
        { speaker: 'FEMALE', text: 'Hi, Mike.' },
        { speaker: 'MALE', text: 'Hello, Amy.' },
      ],
    }],
  }],
};

test('listeningAudioForm defaults to slow_clear script parameters and builds override payload', () => {
  const {
    buildListeningAudioPayload, formatListeningSummary, initListeningFormState, normalizeRatePercent,
  } = loadMentionModule('listeningAudioForm');
  const form = initListeningFormState(listening, { listening_config: { dialogue_read_count: 3 } });
  assert.equal(form.rateProfile, 'slow_clear');
  assert.equal(form.rates.NARRATOR, '-12%');
  assert.equal(form.rates.FEMALE, '-20%');
  assert.equal(form.rates.MALE, '-20%');
  assert.equal(form.rates.PASSAGE, '-23%');
  assert.equal(form.includeTrialDialog, true);
  assert.equal(form.readCounts['1'], 3);
  assert.match(formatListeningSummary(form), /慢速清晰/);

  form.rates.FEMALE = '-25';
  form.itemsBySection['1'][0].readCount = 2;
  form.itemsBySection['1'][0].turns[0].text = 'Hello, Mike!';
  const payload = buildListeningAudioPayload(form, listening);
  assert.equal(payload.rates.FEMALE, '-25%');
  assert.equal(payload.include_trial_dialog, true);
  assert.equal(payload.item_first_repeat, true);
  assert.equal(payload.read_counts['1'], 3);
  assert.equal(payload.item_texts['1'][0].read_count, 2);
  assert.equal(payload.item_texts['1'][0].turns[0].text, 'Hello, Mike!');
  assert.equal(normalizeRatePercent('-99%', '-20%'), '-50%');
  assert.equal(normalizeRatePercent('15', '-20%'), '+15%');
});
