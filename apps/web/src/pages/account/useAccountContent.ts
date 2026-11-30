import { useEffect, useMemo, useState } from 'react';
import { api } from '../../lib/api';
import { loadPresentationSession } from '../presentations/presentationSessionStorage';
import {
  SAMPLE_PAPERS,
  SAMPLE_PPTS,
  type AccountPaperItem,
  type AccountPptItem,
} from './accountData';

function formatDate(raw?: string): string {
  if (!raw) return '最近更新';
  return raw.replace('T', ' ').slice(0, 16);
}

export function useAccountContent() {
  const [realPapers, setRealPapers] = useState<AccountPaperItem[]>([]);
  const [loadedRealPapers, setLoadedRealPapers] = useState(false);

  useEffect(() => {
    let alive = true;
    void api.getWorkbenchSessions()
      .then((res) => {
        if (!alive) return;
        const mapped: AccountPaperItem[] = (res.items || []).map((item) => ({
          id: item.session_id,
          title: item.title || '未命名试卷',
          meta: `版本 v${item.version} · 工作台试卷会话`,
          statusLabel: '可继续编辑',
          statusTone: 'draft',
          creditsCost: 6,
          updatedAt: formatDate(item.updated_at),
          href: `/?session=${encodeURIComponent(item.session_id)}`,
        }));
        setRealPapers(mapped);
        setLoadedRealPapers(true);
      })
      .catch(() => {
        if (alive) setLoadedRealPapers(false);
      });
    return () => { alive = false; };
  }, []);

  const realPpts = useMemo<AccountPptItem[]>(() => {
    const saved = loadPresentationSession(window.localStorage);
    if (!saved?.activeJob) return [];
    const job = saved.activeJob;
    const done = job.lastStatus === 'COMPLETED';
    const failed = job.lastStatus === 'FAILED';
    return [{
      id: job.jobId,
      topic: job.topic || '未命名演示文稿',
      slideCount: job.slideCount || 8,
      subtitle: '本地近期生成任务 · 可编辑 PPTX',
      statusLabel: done ? '已完成' : failed ? '生成失败' : '生成中',
      statusTone: done ? 'done' : failed ? 'failed' : 'running',
      creditsCost: 8,
      updatedAt: '最近记录',
      href: '/ppt',
    }];
  }, []);

  const usingSamplePapers = !(loadedRealPapers && realPapers.length > 0);
  const usingSamplePpts = realPpts.length === 0;
  const papers = usingSamplePapers ? SAMPLE_PAPERS : realPapers;
  const ppts = usingSamplePpts ? SAMPLE_PPTS : [...realPpts, ...SAMPLE_PPTS];

  return { papers, ppts, usingSamplePapers, usingSamplePpts };
}
