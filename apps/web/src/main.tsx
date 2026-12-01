import './lib/randomUuidPolyfill';
import React from 'react';
import ReactDOM from 'react-dom/client';
import { initTheme } from './lib/theme';
import './index.css';

initTheme();

const App = React.lazy(() => import('./App'));
const ProjectOverview = import.meta.env.DEV && window.location.pathname === '/project'
  ? React.lazy(() => import('./pages/ProjectOverview'))
  : null;

const PresentationEntry = /^\/ppt\/?$/.test(window.location.pathname)
  ? React.lazy(() => import('./pages/presentations/PresentationEntry'))
  : null;

const PricingEntry = /^\/pricing\/?$/.test(window.location.pathname)
  ? React.lazy(() => import('./pages/pricing/PricingEntry'))
  : null;

const AccountEntry = /^\/account\/?$/.test(window.location.pathname)
  ? React.lazy(() => import('./pages/account/AccountEntry'))
  : null;

const authMatch = /^\/(login|register)\/?$/.exec(window.location.pathname);
const AuthEntry = authMatch
  ? React.lazy(() => import('./pages/auth/AuthEntry'))
  : null;
const authInitialMode: 'login' | 'register' = authMatch?.[1] === 'register' ? 'register' : 'login';

if (PresentationEntry) document.title = 'PPT 制作 · 知卷';
if (PricingEntry) document.title = '定价方案 · 知卷';
if (AccountEntry) document.title = '个人中心 · 知卷';
if (AuthEntry) document.title = authInitialMode === 'register' ? '注册 · 知卷' : '登录 · 知卷';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <React.Suspense fallback={<p role="status">正在打开工作台…</p>}>
      {PresentationEntry ? (
        <PresentationEntry />
      ) : PricingEntry ? (
        <PricingEntry />
      ) : AccountEntry ? (
        <AccountEntry />
      ) : AuthEntry ? (
        <AuthEntry initialMode={authInitialMode} />
      ) : ProjectOverview ? (
        <ProjectOverview />
      ) : (
        <App />
      )}
    </React.Suspense>
  </React.StrictMode>
);
