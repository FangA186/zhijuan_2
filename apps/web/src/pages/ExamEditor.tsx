import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, Eye, Info, ShieldCheck } from 'lucide-react';
import { GeneratedCandidate, QuestionPublic } from '../types/candidate';
import { ValidationRecord } from '../types/validation';
import type { ExamSpec } from '../types/spec';
import { api } from '../lib/api';
import { makePublicProjection } from '../lib/projection';
import { ExamEditorCanvas } from './exam-editor/ExamEditorCanvas';
import { ExamEditorEvidence } from './exam-editor/ExamEditorEvidence';
import { ExamEditorQuestionList } from './exam-editor/ExamEditorQuestionList';

interface ExamEditorProps { spec: ExamSpec; onGoToReview: () => void; onSaved?: (candidate: GeneratedCandidate) => Promise<void> | void; }
export const ExamEditor: React.FC<ExamEditorProps> = ({ spec, onGoToReview, onSaved }) => {
  const [candidates, setCandidates] = useState<GeneratedCandidate[]>([]);
  const [validationRecords, setValidationRecords] = useState<Record<string, ValidationRecord>>({});
  const [selectedId, setSelectedId] = useState('slot_01');
  const [isStudentView, setIsStudentView] = useState(false);
  const [activeRightTab, setActiveRightTab] = useState<'answer' | 'blind_solve' | 'evidence'>('answer');
  const [isSaving, setIsSaving] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);
  const [saveToast, setSaveToast] = useState<string | null>(null);
  const unsavedIds = useRef(new Set<string>());

  useEffect(() => { void loadData(); }, []);
  const loadData = async () => {
    setCandidates(await api.getCandidates());
    setValidationRecords(await api.getValidationRecords());
  };
  const currentCandidate = candidates.find(candidate => candidate.public.local_id === selectedId) || candidates[0];
  const currentRecords = Object.fromEntries(Object.entries(validationRecords).filter(([id]) => !unsavedIds.current.has(id)));
  const currentValidation = currentCandidate ? currentRecords[currentCandidate.public.local_id] : null;
  if (!currentCandidate) return <div className="p-8 text-center text-slate-500">正在加载题目编辑工作台...</div>;

  const currentPromptText = currentCandidate.public.prompt.map(block => block.type === 'text' ? block.text : block.type === 'math' ? `$${block.latex}$` : '').join(' ');
  const editQuestion = (question: QuestionPublic, id: string, update: (item: QuestionPublic) => QuestionPublic): QuestionPublic =>
    question.local_id === id ? update(question) : { ...question, children: question.children.map(child => editQuestion(child, id, update)) };
  const markUnsaved = () => {
    unsavedIds.current.add(currentCandidate.public.local_id);
    setValidationRecords(current => { const next = { ...current }; delete next[currentCandidate.public.local_id]; return next; });
    setSaveToast('本地修改尚未保存；旧检查不适用于当前编辑内容。');
  };
  const handlePromptChange = (text: string, id = currentCandidate.public.local_id) => { markUnsaved(); setCandidates(current => current.map(candidate => candidate.public.local_id === currentCandidate.public.local_id
    ? { ...candidate, public: editQuestion(candidate.public, id, item => ({ ...item, prompt: [{ type: 'text', text }] })) }
    : candidate)); };
  const handleOptionChange = (optionId: string, text: string, questionId = currentCandidate.public.local_id) => { markUnsaved(); setCandidates(current => current.map(candidate => candidate.public.local_id === currentCandidate.public.local_id
    ? { ...candidate, public: editQuestion(candidate.public, questionId, item => ({ ...item, options: item.options.map(option => option.id === optionId ? { ...option, content: [{ type: 'text', text }] } : option) })) }
    : candidate)); };
  const handleSave = async () => {
    if (isSaving || isRegenerating) return;
    setIsSaving(true);
    setSaveToast(null);
    let saved = false;
    try {
      const updated = await api.updateCandidate(currentCandidate);
      saved = true;
      unsavedIds.current.delete(updated.public.local_id);
      setCandidates(current => current.map(candidate => candidate.public.local_id === updated.public.local_id ? updated : candidate));
      setValidationRecords(current => { const next = { ...current }; delete next[updated.public.local_id]; return next; });
      await onSaved?.(updated);
      setValidationRecords(await api.getValidationRecords());
      setSaveToast('题面已保存并读取当前检查状态；请按新版本重新复核。');
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      setSaveToast(saved ? `题面已保存，但刷新检查或预览失败：${detail}。请重新读取服务端版本。`
        : `保存未能完成：${detail}。本地修改已保留，请核对服务端版本后再操作。`);
    } finally {
      setIsSaving(false);
    }
  };
  const handleRegenerate = async () => {
    if (isSaving || isRegenerating) return;
    setIsRegenerating(true);
    try {
      const updated = await api.regenerateQuestion(currentCandidate.public.local_id);
      unsavedIds.current.delete(updated.public.local_id);
      setCandidates(current => current.map(candidate => candidate.public.local_id === updated.public.local_id ? updated : candidate));
      setValidationRecords(current => { const next = { ...current }; delete next[updated.public.local_id]; return next; });
      await onSaved?.(updated);
      setValidationRecords(await api.getValidationRecords());
      setSaveToast('已完成单题重新构思与独立做题验算！');
    } catch (err) {
      console.error(err);
      setSaveToast('重新生成失败，请检查后端服务与网络连接。');
    } finally {
      setIsRegenerating(false);
      setTimeout(() => setSaveToast(null), 4000);
    }
  };
  const displayedQuestion = isStudentView ? makePublicProjection(currentCandidate) : currentCandidate.public;
  const displayedCandidate = isStudentView ? { public: displayedQuestion, private: { answers: [] } } : currentCandidate;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-4">
      <header className="bg-white px-6 py-3.5 rounded-2xl border border-slate-200 shadow-xs flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-brand-100 text-brand-800">阶段三 · 试卷排版与修改</span>
          <h1 className="text-lg font-bold text-slate-900 flex items-center gap-2">试卷排版与修改 (题目工作台)</h1>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={() => setIsStudentView(value => !value)} className={`px-3.5 py-1.5 rounded-xl border text-xs font-bold flex items-center gap-1.5 transition ${isStudentView ? 'bg-emerald-600 text-white border-emerald-600 shadow-xs' : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'}`}>
            {isStudentView ? <ShieldCheck className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            <span>{isStudentView ? '返回教师编辑' : '预览学生作答视角'}</span>
          </button>
          <button onClick={onGoToReview} className="px-4 py-1.5 bg-brand-600 hover:bg-brand-700 text-white font-bold text-xs rounded-xl flex items-center gap-1.5 shadow-sm transition">
            <span>进入智能质检与定稿</span><ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </header>
      {saveToast && <div role="status" className="p-3 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900 flex items-center gap-2 animate-fadeIn"><Info className="w-4 h-4 text-amber-600 shrink-0" /><span>{saveToast}</span></div>}
      <div className={`grid grid-cols-1 ${isStudentView ? 'lg:grid-cols-8' : 'lg:grid-cols-12'} gap-5 items-start`}>
        <ExamEditorQuestionList spec={spec} candidates={candidates} validationRecords={currentRecords} currentId={currentCandidate.public.local_id} onSelect={setSelectedId} />
        <ExamEditorCanvas
          candidate={displayedCandidate} promptText={currentPromptText} displayedPrompt={displayedQuestion.prompt}
          isStudentView={isStudentView} isSaving={isSaving} isRegenerating={isRegenerating}
          onPromptChange={handlePromptChange} onOptionChange={handleOptionChange}
          onSave={handleSave} onRegenerate={handleRegenerate}
        />
        {!isStudentView && <ExamEditorEvidence candidate={currentCandidate} validation={currentValidation} activeTab={activeRightTab} onTabChange={setActiveRightTab} />}
      </div>
    </div>
  );
};
