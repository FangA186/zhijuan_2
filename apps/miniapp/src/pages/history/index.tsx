import Taro, { useDidShow, usePullDownRefresh } from '@tarojs/taro';
import { View, Text, Input } from '@tarojs/components';
import { useMemo, useState } from 'react';
import { ExamPaperBg } from '@/components/ExamPaperBg';
import { NavBar } from '@/components/NavBar';
import { Icon } from '@/components/Icon';
import { listSessions } from '@/lib/apiWorkbench';
import { saveDraftExam } from '@/lib/sessionStore';
import type { SessionSummary } from '@/lib/types';
import './index.scss';

const FILTERS = ['全部', '已定稿', '编辑中', '含听力', '批量卷'] as const;

const SAMPLE_HISTORY: Array<SessionSummary & { tag: string; meta: string }> = [
  {
    session_id: 'sample-1',
    exam_id: 'ex-1',
    title: '2026秋九年级数学期中模拟卷',
    version: 3,
    updated_at: '2026-11-26 14:20',
    tag: '编辑中',
    meta: '人教版 · 26题',
  },
  {
    session_id: 'sample-2',
    exam_id: 'ex-2',
    title: '八年级英语 Unit 4 单元测试（含听力）',
    version: 5,
    updated_at: '2026-11-25 18:10',
    tag: '已定稿',
    meta: 'Word / PDF / MP3',
  },
  {
    session_id: 'sample-3',
    exam_id: 'ex-3',
    title: '七年级语文期中批量卷（共3套）',
    version: 2,
    updated_at: '2026-11-22 10:05',
    tag: '批量卷',
    meta: '3套平行卷',
  },
];

export default function HistoryPage() {
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>('全部');
  const [items, setItems] = useState<SessionSummary[]>([]);
  const [offline, setOffline] = useState(false);

  const load = async () => {
    try {
      const res = await listSessions();
      setItems(res.items || []);
      setOffline(false);
    } catch {
      setOffline(true);
    } finally {
      Taro.stopPullDownRefresh();
    }
  };

  useDidShow(() => { void load(); });
  usePullDownRefresh(() => { void load(); });

  const displayList = useMemo(() => {
    const q = query.trim().toLowerCase();
    const base = items.length
      ? items.map((s) => ({ ...s, tag: '工作会话', meta: `版本 v${s.version}` }))
      : SAMPLE_HISTORY;
    return base.filter((row) => {
      if (q && !row.title.toLowerCase().includes(q)) return false;
      if (filter === '全部') return true;
      if (filter === '含听力') return row.title.includes('英语') || row.meta.includes('MP3');
      if (filter === '批量卷') return row.tag === '批量卷' || row.title.includes('批量');
      return row.tag === filter || items.length > 0;
    });
  }, [items, query, filter]);

  const openItem = (row: SessionSummary) => {
    const isSample = row.session_id.startsWith('sample-');
    saveDraftExam({
      sessionId: isSample ? '' : row.session_id,
      version: row.version,
      title: row.title,
    });
    Taro.navigateTo({
      url: isSample
        ? '/pages/exam/edit/index'
        : `/pages/exam/prepare/index?sessionId=${encodeURIComponent(row.session_id)}`,
    });
  };

  return (
    <View className="zj-page">
      <ExamPaperBg variant="subtle" />
      <NavBar
        title="历史试卷"
        rightSlot={
          <View className="zj-btn-mini" onClick={() => void load()}>
            <Icon name="refresh" size={14} color="#1d1e20" />
          </View>
        }
      />

      <View className="zj-content">
        {offline ? (
          <View className="zj-hist-notice">
            <Text className="zj-muted">本地后端未连接，以下为样例预览，点击右侧刷新重连。</Text>
          </View>
        ) : null}

        <View className="zj-search-box">
          <Icon name="search" size={15} color="#666d75" />
          <Input
            className="zj-search-input"
            value={query}
            placeholder="搜索试卷名称、学科或年级"
            onInput={(e) => setQuery(e.detail.value)}
          />
        </View>

        <View className="zj-hist-filters">
          {FILTERS.map((f) => (
            <View
              key={f}
              className={`zj-hist-chip ${filter === f ? 'zj-hist-chip-on' : ''}`}
              onClick={() => setFilter(f)}
            >
              <Text>{f}</Text>
            </View>
          ))}
        </View>

        <View className="zj-hist-list">
          {displayList.map((row) => (
            <View key={row.session_id} className="zj-card zj-hist-card" onClick={() => openItem(row)}>
              <View className="zj-hist-top">
                <Text className="zj-hist-title">{row.title}</Text>
                <Text className={`zj-pill ${row.tag === '已定稿' ? 'zj-pill-ok' : ''}`}>{row.tag}</Text>
              </View>
              <View className="zj-hist-foot">
                <Text className="zj-muted">{`${row.meta} · ${row.updated_at.slice(0, 16)}`}</Text>
                <View className="zj-hist-go">
                  <Text>{row.tag === '已定稿' ? '查看' : '继续编辑'}</Text>
                  <Icon name="arrow-right" size={14} color="#1d1e20" />
                </View>
              </View>
            </View>
          ))}
        </View>
      </View>
    </View>
  );
}
