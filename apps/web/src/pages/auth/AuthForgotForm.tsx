import { ArrowLeft, CheckCircle2 } from 'lucide-react';
import type { FormEvent } from 'react';
import type { AuthFormErrors, AuthFormValues } from './authValidation';

interface AuthForgotFormProps {
  values: AuthFormValues;
  errors: AuthFormErrors;
  countdown: number;
  codeSentHint: boolean;
  resetDone: boolean;
  onChange: <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => void;
  onSendCode: () => void;
  onBack: () => void;
  onSubmit: (event: FormEvent) => void;
}

export function AuthForgotForm({
  values, errors, countdown, codeSentHint, resetDone, onChange, onSendCode, onBack, onSubmit,
}: AuthForgotFormProps) {
  return (
    <div className="auth-card-inner">
      <button type="button" className="auth-back-link" onClick={onBack}>
        <ArrowLeft size={14} aria-hidden="true" /> 返回登录
      </button>
      <h1>重置密码</h1>
      <p className="auth-sub">验证注册手机号后即可设置新密码。</p>
      {resetDone ? (
        <div className="auth-reset-done">
          <CheckCircle2 size={20} aria-hidden="true" />
          <div>
            <strong>密码已更新</strong>
            <p>请使用新密码返回登录工作台。</p>
          </div>
        </div>
      ) : (
        <form className="auth-form" onSubmit={onSubmit} noValidate>
          <label className="auth-field">
            <span className="auth-label">手机号</span>
            <input
              type="tel"
              inputMode="numeric"
              maxLength={11}
              placeholder="请输入 11 位手机号"
              value={values.phone}
              onChange={(e) => onChange('phone', e.target.value.replace(/\D/g, '').slice(0, 11))}
              className={errors.phone ? 'has-error' : ''}
            />
            {errors.phone && <span className="auth-error">{errors.phone}</span>}
          </label>
          <label className="auth-field">
            <span className="auth-label">短信验证码</span>
            <div className="auth-code-row">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                placeholder="6 位数字验证码"
                value={values.code}
                onChange={(e) => onChange('code', e.target.value.replace(/\D/g, '').slice(0, 6))}
                className={errors.code ? 'has-error' : ''}
              />
              <button type="button" className="auth-code-btn" disabled={countdown > 0} onClick={onSendCode}>
                {countdown > 0 ? `${countdown}s 后重发` : '获取验证码'}
              </button>
            </div>
            {codeSentHint && !errors.code && <span className="auth-hint">预览模式已发送验证码：123456</span>}
            {errors.code && <span className="auth-error">{errors.code}</span>}
          </label>
          <label className="auth-field">
            <span className="auth-label">新密码</span>
            <input
              type="password"
              placeholder="至少 8 位字母或数字"
              value={values.password}
              onChange={(e) => onChange('password', e.target.value)}
              className={errors.password ? 'has-error' : ''}
            />
            {errors.password && <span className="auth-error">{errors.password}</span>}
          </label>
          <button type="submit" className="auth-submit-btn">确认重置密码</button>
        </form>
      )}
    </div>
  );
}
