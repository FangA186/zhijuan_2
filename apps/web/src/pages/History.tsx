import React, { useState, useEffect } from 'react';
import { Plus, Search, Calendar, ArrowUpRight, FolderOpen, RefreshCw } from 'lucide-react';
import { api } from '../lib/api';
import { formatScoreX100 } from '../lib/scoring';

interface HistoryProps {
  onNewExam: () => void;
  onRestoreExam?: (examId: string) => void;
}

export const History: React.FC<HistoryProps> = ({ onNewExam, onRestoreExam }) => {
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'PUBLISHED' | 'REVIEWED' | 'DRAFT'>('ALL');

  const loadExams = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.getExamList();
      setHistoryList(list || []);
    } catch (err: any) {
      console.error('加载历史试卷失败', err);
      setError(err?.message || '读取历史列表失败，请稍后重试');
      setHistoryList([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadExams();
  }, []);

  const filteredList = historyList.filter((item) => {
    const matchQuery = !searchQuery || (item.title && item.title.includes(searchQuery)) || (item.stage_label && item.stage_label.includes(searchQuery));
    const matchStatus = statusFilter === 'ALL' || item.status === statusFilter;
    return matchQuery && matchStatus;
  });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6 animate-in fade-in duration-200">
      <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-2xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
              试卷管理
            </span>
            <h1 className="text-xl font-bold text-slate-900">历史试卷与归档库</h1>
          </div>
          <p className="text-xs text-slate-500">
            查询真实归档与定稿发布的试卷版本，支持按条目恢复工作台或进行版本追溯。
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={loadExams}
            disabled={loading}
            className="p-2 text-slate-500 hover:text-slate-800 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-xl transition cursor-pointer"
            title="刷新试卷列表"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            type="button"
            onClick={onNewExam}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-xs shadow-indigo-500/20 transition flex items-center gap-2 shrink-0 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>创建新试卷</span>
          </button>
        </div>
      </div>

      <div className="p-4 bg-white rounded-2xl border border-slate-200 shadow-2xs flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="搜索试卷标题或学段..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-xl text-slate-800 focus:bg-white focus:ring-2 focus:ring-indigo-500 focus:outline-hidden"
          />
        </div>

        <div className="flex items-center gap-1.5 w-full sm:w-auto text-xs">
          <span className="text-slate-400 mr-1">状态:</span>
          {(['ALL', 'PUBLISHED', 'REVIEWED', 'DRAFT'] as const).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1 rounded-lg font-medium transition cursor-pointer ${
                statusFilter === st
                  ? 'bg-indigo-600 text-white shadow-2xs font-semibold'
                  : 'bg-slate-50 hover:bg-slate-100 text-slate-600 border border-slate-200'
              }`}
            >
              {{ ALL: '全部', PUBLISHED: '已发布', REVIEWED: '已审核', DRAFT: '草稿' }[st]}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="p-16 text-center text-slate-400 text-xs flex flex-col items-center gap-2">
          <RefreshCw className="w-5 h-5 animate-spin text-indigo-500" />
          <span>正在读取归档试卷列表…</span>
        </div>
      ) : error ? (
        <div role="alert" className="p-8 bg-rose-50 border border-rose-200 rounded-2xl text-center text-xs text-rose-800 space-y-2">
          <p>{error}</p>
          <button type="button" onClick={loadExams} className="text-indigo-600 underline font-semibold cursor-pointer">
            重新尝试
          </button>
        </div>
      ) : filteredList.length === 0 ? (
        <div className="bg-white rounded-3xl border border-slate-200 p-12 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mx-auto">
            <FolderOpen className="w-6 h-6" />
          </div>
          <h3 className="font-bold text-slate-800 text-sm">
            {searchQuery || statusFilter !== 'ALL' ? '未找到符合条件的试卷' : '暂无历史保存或已发布试卷'}
          </h3>
          <p className="text-xs text-slate-500 max-w-sm mx-auto">
            {searchQuery || statusFilter !== 'ALL' ? '请尝试清除搜索关键字或重置状态过滤条件。' : '新生成的试卷在审核定稿或保存后将在此处统一归档。'}
          </p>
          {(!searchQuery && statusFilter === 'ALL') && (
            <button
              type="button"
              onClick={onNewExam}
              className="mt-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs rounded-xl shadow-xs transition cursor-pointer"
            >
              立即前往命题
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredList.map((exam) => (
            <div
              key={exam.id}
              className="bg-white p-5 rounded-2xl border border-slate-200 shadow-2xs hover:shadow-md transition space-y-3 flex flex-col justify-between"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
                    {exam.stage_label || '标准试卷'}
                  </span>
                  <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    exam.status === 'PUBLISHED' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600'
                  }`}>
                    {exam.status === 'PUBLISHED' ? '已定稿发布' : exam.status || '未定稿'}
                  </span>
                </div>
                <h4 className="font-bold text-slate-900 text-sm leading-snug line-clamp-2">
                  {exam.title || '无标题试卷'}
                </h4>
                <div className="text-xs text-slate-500 flex items-center gap-2">
                  <span>满分: {formatScoreX100(exam.total_score_x100 || 10000)} 分</span>
                  <span>·</span>
                  <span>题量: {exam.question_count ?? exam.sections?.length ?? '-'} 题</span>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-400">
                <div className="flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{exam.created_at || '近期'}</span>
                </div>
                {onRestoreExam ? (
                  <button
                    type="button"
                    onClick={() => onRestoreExam(exam.id)}
                    className="text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1 cursor-pointer"
                  >
                    <span>调取此卷</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                ) : (
                  <span className="text-slate-400 text-[11px]">只读归档</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
