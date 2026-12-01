import { ArrowLeft, ArrowRight, BookOpen, CheckCircle2, CreditCard, LogOut } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { ThemeSwitcher } from '../../components/ThemeSwitcher';
import {
  loginTeacherAccount,
  logoutTeacherAccount,
  registerTeacherAccount,
  syncTeacherSession,
} from '../../lib/apiAuth';
import { readPreviewAccount, type PreviewAccount } from '../../lib/authSession';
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
  const [values, setValues] = useState<AuthFormValues>(INITIAL_AUTH_VALUES);
  const [errors, setErrors] = useState<AuthFormErrors>({});
  const [serverError, setServerError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [account, setAccount] = useState<PreviewAccount | null>(() => readPreviewAccount());

  useEffect(() => {
    void syncTeacherSession().then((synced) => setAccount(synced));
  }, []);

  const switchMode = (next: 'login' | 'register') => {
    setMode(next);
    setErrors({});
    setServerError('');
    document.title = next === 'login' ? '登录 · 知卷' : '注册 · 知卷';
    window.history.replaceState(null, '', next === 'login' ? '/login' : '/register');
  };

  const updateField = <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => {
    setValues((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
    setServerError('');
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateAuthForm(mode, values);
    setErrors(nextErrors);
    setServerError('');
    if (Object.keys(nextErrors).length > 0) return;

    setSubmitting(true);
    try {
      const saved = mode === 'register'
        ? await registerTeacherAccount({
            name: values.name,
            identifier: values.identifier,
            password: values.password,
            accountType: values.accountType,
            schoolName: values.schoolName,
            stage: values.stage,
          })
        : await loginTeacherAccount(values.identifier, values.password);
      setAccount(saved);
    } catch (err) {
      setServerError(err instanceof Error ? err.message : '操作失败，请重试。');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSignOut = async () => {
    await logoutTeacherAccount();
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
                  <a href="/" className="auth-submit-btn">
                    进入出卷工作台 <ArrowRight size={16} aria-hidden="true" />
                  </a>
                  <a href="/account" className="auth-secondary-btn">进入个人中心</a>
                  <a href="/pricing" className="auth-secondary-btn">查看套餐与点数</a>
                  <button type="button" className="auth-ghost-btn" onClick={() => void handleSignOut()}>
                    <LogOut size={15} aria-hidden="true" /> 切换其他账号
                  </button>
                </div>
              </div>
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
                  {mode === 'login' ? '使用手机号或邮箱密码登录工作台。' : '支持个人教师与学校教研组开通使用。'}
                </p>
                <AuthFormFields
                  mode={mode}
                  values={values}
                  errors={errors}
                  serverError={serverError}
                  submitting={submitting}
                  showPassword={showPassword}
                  onChange={updateField}
                  onTogglePassword={() => setShowPassword((prev) => !prev)}
                  onSubmit={(e) => void handleSubmit(e)}
                />
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
