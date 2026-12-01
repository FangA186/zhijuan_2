import { Eye, EyeOff } from 'lucide-react';
import type { FormEvent } from 'react';
import { AuthRegisterIdentity } from './AuthRegisterIdentity';
import type { AuthFormErrors, AuthFormValues } from './authValidation';

interface AuthFormFieldsProps {
  mode: 'login' | 'register';
  values: AuthFormValues;
  errors: AuthFormErrors;
  serverError: string;
  submitting: boolean;
  showPassword: boolean;
  onChange: <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => void;
  onTogglePassword: () => void;
  onSubmit: (event: FormEvent) => void;
}

export function AuthFormFields(props: AuthFormFieldsProps) {
  const { mode, values, errors, serverError, submitting, showPassword, onChange, onTogglePassword, onSubmit } = props;

  return (
    <form className="auth-form" onSubmit={onSubmit} noValidate>
      {mode === 'register' && (
        <AuthRegisterIdentity values={values} errors={errors} onChange={onChange} />
      )}

      <label className="auth-field">
        <span className="auth-label">手机号或邮箱</span>
        <input
          type="text"
          autoComplete="username"
          placeholder="请输入 11 位手机号或邮箱"
          value={values.identifier}
          onChange={(e) => onChange('identifier', e.target.value)}
          className={errors.identifier ? 'has-error' : ''}
        />
        {errors.identifier && <span className="auth-error">{errors.identifier}</span>}
      </label>

      <label className="auth-field">
        <div className="auth-label-row">
          <span className="auth-label">{mode === 'register' ? '设置密码' : '密码'}</span>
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

      {serverError && <p role="alert" className="auth-error">{serverError}</p>}

      <button type="submit" className="auth-submit-btn" disabled={submitting}>
        {submitting ? '正在提交…' : mode === 'login' ? '登录工作台' : '创建账号并领取 30 点'}
      </button>
    </form>
  );
}
