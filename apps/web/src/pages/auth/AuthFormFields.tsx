import { Eye, EyeOff } from 'lucide-react';
import type { FormEvent } from 'react';
import { AuthRegisterIdentity } from './AuthRegisterIdentity';
import type { AuthFormErrors, AuthFormValues } from './authValidation';

interface AuthFormFieldsProps {
  mode: 'login' | 'register';
  loginMethod: 'sms' | 'password';
  values: AuthFormValues;
  errors: AuthFormErrors;
  showPassword: boolean;
  countdown: number;
  codeSentHint: boolean;
  onChange: <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => void;
  onLoginMethodChange: (method: 'sms' | 'password') => void;
  onTogglePassword: () => void;
  onSendCode: () => void;
  onForgotOpen: () => void;
  onSubmit: (event: FormEvent) => void;
}

export function AuthFormFields(props: AuthFormFieldsProps) {
  const {
    mode, loginMethod, values, errors, showPassword, countdown, codeSentHint,
    onChange, onLoginMethodChange, onTogglePassword, onSendCode, onForgotOpen, onSubmit,
  } = props;

  return (
    <form className="auth-form" onSubmit={onSubmit} noValidate>
      {mode === 'login' ? (
        <div className="auth-method-tabs" role="tablist" aria-label="登录方式">
          <button
            type="button"
            role="tab"
            aria-selected={loginMethod === 'sms'}
            className={loginMethod === 'sms' ? 'is-active' : ''}
            onClick={() => onLoginMethodChange('sms')}
          >
            验证码登录
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={loginMethod === 'password'}
            className={loginMethod === 'password' ? 'is-active' : ''}
            onClick={() => onLoginMethodChange('password')}
          >
            密码登录
          </button>
        </div>
      ) : (
        <AuthRegisterIdentity values={values} errors={errors} onChange={onChange} />
      )}

      {mode === 'login' && loginMethod === 'password' ? (
        <label className="auth-field">
          <span className="auth-label">手机号或邮箱</span>
          <input
            type="text"
            autoComplete="username"
            placeholder="请输入手机号或邮箱"
            value={values.identifier}
            onChange={(e) => onChange('identifier', e.target.value)}
            className={errors.identifier ? 'has-error' : ''}
          />
          {errors.identifier && <span className="auth-error">{errors.identifier}</span>}
        </label>
      ) : (
        <label className="auth-field">
          <span className="auth-label">手机号</span>
          <input
            type="tel"
            inputMode="numeric"
            maxLength={11}
            autoComplete="tel"
            placeholder="请输入 11 位手机号"
            value={values.phone}
            onChange={(e) => onChange('phone', e.target.value.replace(/\D/g, '').slice(0, 11))}
            className={errors.phone ? 'has-error' : ''}
          />
          {errors.phone && <span className="auth-error">{errors.phone}</span>}
        </label>
      )}

      {(mode === 'register' || loginMethod === 'sms') && (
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
            <button
              type="button"
              className="auth-code-btn"
              disabled={countdown > 0}
              onClick={onSendCode}
            >
              {countdown > 0 ? `${countdown}s 后重发` : '获取验证码'}
            </button>
          </div>
          {codeSentHint && !errors.code && (
            <span className="auth-hint">预览模式已发送验证码：123456</span>
          )}
          {errors.code && <span className="auth-error">{errors.code}</span>}
        </label>
      )}

      {(mode === 'register' || loginMethod === 'password') && (
        <label className="auth-field">
          <div className="auth-label-row">
            <span className="auth-label">{mode === 'register' ? '设置密码' : '密码'}</span>
            {mode === 'login' && (
              <button type="button" className="auth-text-link" onClick={onForgotOpen}>
                忘记密码？
              </button>
            )}
          </div>
          <div className="auth-password-wrap">
            <input
              type={showPassword ? 'text' : 'password'}
              autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
              placeholder={mode === 'register' ? '至少 8 位字母或数字' : '请输入密码'}
              value={values.password}
              onChange={(e) => onChange('password', e.target.value)}
              className={errors.password ? 'has-error' : ''}
            />
            <button
              type="button"
              className="auth-eye-btn"
              aria-label={showPassword ? '隐藏密码' : '显示密码'}
              onClick={onTogglePassword}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
          {errors.password && <span className="auth-error">{errors.password}</span>}
        </label>
      )}

      {mode === 'register' && (
        <div className="auth-field">
          <label className="auth-agree">
            <input
              type="checkbox"
              checked={values.agreed}
              onChange={(e) => onChange('agreed', e.target.checked)}
            />
            <span>
              我已阅读并同意 <a href="#terms" onClick={(e) => e.preventDefault()}>服务协议</a> 与{' '}
              <a href="#privacy" onClick={(e) => e.preventDefault()}>隐私政策</a>
            </span>
          </label>
          {errors.agreed && <span className="auth-error">{errors.agreed}</span>}
        </div>
      )}

      <button type="submit" className="auth-submit-btn">
        {mode === 'login' ? '登录工作台' : '创建账号并领取 30 点'}
      </button>
    </form>
  );
}
