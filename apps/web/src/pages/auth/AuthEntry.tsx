import { ArrowLeft, ArrowRight, BookOpen, CheckCircle2, CreditCard, LogOut } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import {
  clearPreviewAccount,
  isValidMainlandPhone,
  readPreviewAccount,
  savePreviewAccount,
  type PreviewAccount,
} from '../../lib/authSession';
import { AuthForgotForm } from './AuthForgotForm';
import { AuthFormFields } from './AuthFormFields';
import { AuthVisualAside } from './AuthVisualAside';
import {
  INITIAL_AUTH_VALUES,
  validateAuthForm,
  type AuthFormErrors,
  type AuthFormValues,
} from './authValidation';
import '../conversation/workbenchTheme.css';
import '../conversation/workbenchEntry.css';
import './authPage.css';

export default function AuthEntry({ initialMode = 'login' }: { initialMode?: 'login' | 'register' }) {
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [loginMethod, setLoginMethod] = useState<'sms' | 'password'>('sms');
  const [forgotMode, setForgotMode] = useState(false);
  const [resetDone, setResetDone] = useState(false);
  const [values, setValues] = useState<AuthFormValues>(INITIAL_AUTH_VALUES);
  const [errors, setErrors] = useState<AuthFormErrors>({});
  const [showPassword, setShowPassword] = useState(false);
  const [countdown, setCountdown] = useState(0);
  const [codeSentHint, setCodeSentHint] = useState(false);
  const [account, setAccount] = useState<PreviewAccount | null>(() => readPreviewAccount());

  useEffect(() => {
    if (countdown <= 0) return;
    const timer = window.setTimeout(() => setCountdown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [countdown]);

  const switchMode = (next: 'login' | 'register') => {
    setMode(next);
    setForgotMode(false);
    setResetDone(false);
    setErrors({});
    document.title = next === 'login' ? '登录 · 知卷' : '注册 · 知卷';
    window.history.replaceState(null, '', next === 'login' ? '/login' : '/register');
  };

  const updateField = <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => {
    setValues((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const handleSendCode = () => {
    if (!isValidMainlandPhone(values.phone)) {
      setErrors((prev) => ({ ...prev, phone: '请先输入有效的 11 位手机号' }));
      return;
    }
    setCountdown(60);
    setCodeSentHint(true);
    setErrors((prev) => ({ ...prev, phone: undefined, code: undefined }));
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateAuthForm(mode, loginMethod, forgotMode, values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    if (forgotMode) {
      setResetDone(true);
      return;
    }
    const existing = readPreviewAccount();
    const displayName = mode === 'register'
      ? values.name.trim()
      : existing?.name || (values.phone ? `教师 ${values.phone.slice(-4)}` : values.identifier.split('@')[0] || '教师账号');
    const saved = savePreviewAccount({
      name: displayName,
      phone: values.phone || existing?.phone || values.identifier,
      accountType: mode === 'register' ? values.accountType : existing?.accountType || 'teacher',
      schoolName: mode === 'register' ? values.schoolName.trim() || undefined : existing?.schoolName,
      stage: mode === 'register' ? values.stage : existing?.stage || 'junior',
      planId: existing?.planId || 'free',
      planLabel: existing?.planLabel || '体验版',
      credits: existing ? existing.credits : 30,
    });
    setAccount(saved);
  };

  const handleSignOut = () => {
    clearPreviewAccount();
    setAccount(null);
  };

  return (
    <div data-workbench="draft_first_v1" className="auth-page min-h-dvh">
      <header className="wb-topbar">
        <a href="/" className="wb-brand" aria-label="返回知卷首页">
          <BookOpen size={23} strokeWidth={1.6} aria-hidden="true" />
          <span>知卷</span>
        </a>
        <div className="wb-top-actions">
          <a className="wb-ppt-link" href="/pricing">
            <CreditCard size={16} aria-hidden="true" />定价方案
          </a>
          <a className="wb-ppt-link" href="/">
            <ArrowLeft size={16} aria-hidden="true" />返回首页
          </a>
          <ThemeSwitcher />
        </div>
      </header>

      <main className="auth-main">
        <div className="wb-paper-background" aria-hidden="true" />
        <section className="auth-shell" aria-label={mode === 'login' ? '账号登录' : '账号注册'}>
          <AuthVisualAside mode={mode} />

          <div className="auth-card">
            {account ? (
              <div className="auth-signed-in">
                <span className="auth-signed-icon" aria-hidden="true"><CheckCircle2 size={28} /></span>
                <h1>已登录，{account.name}</h1>
                <p className="auth-signed-meta">
                  {account.schoolName ? `${account.schoolName} · ` : ''}{account.planLabel} · 剩余{' '}
                  <strong>{account.credits}</strong> 知卷点
                </p>
                <div className="auth-signed-actions">
                  <a href="/account" className="auth-submit-btn">
                    进入个人中心 <ArrowRight size={16} aria-hidden="true" />
                  </a>
                  <a href="/" className="auth-secondary-btn">进入出卷工作台</a>
                  <a href="/pricing" className="auth-secondary-btn">查看套餐与点数</a>
                  <button type="button" className="auth-ghost-btn" onClick={handleSignOut}>
                    <LogOut size={15} aria-hidden="true" /> 切换其他账号
                  </button>
                </div>
              </div>
            ) : forgotMode ? (
              <AuthForgotForm
                values={values}
                errors={errors}
                countdown={countdown}
                codeSentHint={codeSentHint}
                resetDone={resetDone}
                onChange={updateField}
                onSendCode={handleSendCode}
                onBack={() => { setForgotMode(false); setResetDone(false); setErrors({}); }}
                onSubmit={handleSubmit}
              />
            ) : (
              <div className="auth-card-inner">
                <div className="auth-mode-switch" role="tablist" aria-label="登录或注册">
                  <button type="button" role="tab" aria-selected={mode === 'login'}
                    className={mode === 'login' ? 'is-active' : ''} onClick={() => switchMode('login')}>
                    登录
                  </button>
                  <button type="button" role="tab" aria-selected={mode === 'register'}
                    className={mode === 'register' ? 'is-active' : ''} onClick={() => switchMode('register')}>
                    注册
                  </button>
                </div>
                <h1>{mode === 'login' ? '登录知卷' : '注册知卷账号'}</h1>
                <p className="auth-sub">
                  {mode === 'login' ? '使用手机号验证码或账号密码进入工作台。' : '支持个人教师与学校教研组开通使用。'}
                </p>
                <AuthFormFields
                  mode={mode}
                  loginMethod={loginMethod}
                  values={values}
                  errors={errors}
                  showPassword={showPassword}
                  countdown={countdown}
                  codeSentHint={codeSentHint}
                  onChange={updateField}
                  onLoginMethodChange={(method) => { setLoginMethod(method); setErrors({}); }}
                  onTogglePassword={() => setShowPassword((prev) => !prev)}
                  onSendCode={handleSendCode}
                  onForgotOpen={() => { setForgotMode(true); setErrors({}); }}
                  onSubmit={handleSubmit}
                />
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
