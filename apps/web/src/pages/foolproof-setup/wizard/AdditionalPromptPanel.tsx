import React from 'react';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';

export const AdditionalPromptPanel: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => (
  <section className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
    <label htmlFor="additional-prompt" className="block text-sm font-semibold text-slate-900">附加命题提示词（可选）</label>
    <textarea id="additional-prompt" value={model.spec.additional_prompt || ''} maxLength={4000} rows={3}
      placeholder="可补充题材、表达风格或教学要求；留空即可按已确认设置命题。"
      onChange={event => {
        const additional_prompt = event.target.value;
        model.setSpec(previous => previous ? { ...previous, additional_prompt } : previous);
        model.setPreview(null);
      }}
      className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm" />
    <p className="text-xs text-slate-600">用于本次命题，不能覆盖已选教材范围、参考卷结构、题数或分值。修改后需重新规划；提示词随试卷草稿保存。</p>
    <p className="text-right text-xs text-slate-500">{(model.spec.additional_prompt || '').length} / 4000</p>
  </section>
);
