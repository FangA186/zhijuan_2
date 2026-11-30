import type { AuthFormErrors, AuthFormValues } from './authValidation';

interface AuthRegisterIdentityProps {
  values: AuthFormValues;
  errors: AuthFormErrors;
  onChange: <K extends keyof AuthFormValues>(key: K, value: AuthFormValues[K]) => void;
}

const STAGES: Array<{ id: AuthFormValues['stage']; label: string }> = [
  { id: 'primary', label: '小学' },
  { id: 'junior', label: '初中' },
  { id: 'senior', label: '高中' },
];

export function AuthRegisterIdentity({ values, errors, onChange }: AuthRegisterIdentityProps) {
  return (
    <>
      <div className="auth-field">
        <span className="auth-label">账号类型</span>
        <div className="auth-pill-group" role="radiogroup" aria-label="账号类型">
          <button
            type="button"
            role="radio"
            aria-checked={values.accountType === 'teacher'}
            className={values.accountType === 'teacher' ? 'is-selected' : ''}
            onClick={() => onChange('accountType', 'teacher')}
          >
            个人教师
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={values.accountType === 'school'}
            className={values.accountType === 'school' ? 'is-selected' : ''}
            onClick={() => onChange('accountType', 'school')}
          >
            学校 / 教研组
          </button>
        </div>
      </div>

      <div className="auth-row-2">
        <label className="auth-field">
          <span className="auth-label">姓名或称呼</span>
          <input
            type="text"
            placeholder="如：林老师"
            value={values.name}
            onChange={(e) => onChange('name', e.target.value)}
            className={errors.name ? 'has-error' : ''}
          />
          {errors.name && <span className="auth-error">{errors.name}</span>}
        </label>
        <div className="auth-field">
          <span className="auth-label">常教学段</span>
          <div className="auth-stage-group" role="radiogroup" aria-label="常教学段">
            {STAGES.map((stage) => (
              <button
                key={stage.id}
                type="button"
                role="radio"
                aria-checked={values.stage === stage.id}
                className={values.stage === stage.id ? 'is-selected' : ''}
                onClick={() => onChange('stage', stage.id)}
              >
                {stage.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {values.accountType === 'school' && (
        <label className="auth-field">
          <span className="auth-label">学校或教研组名称</span>
          <input
            type="text"
            placeholder="如：杭州第一中学数学教研组"
            value={values.schoolName}
            onChange={(e) => onChange('schoolName', e.target.value)}
            className={errors.schoolName ? 'has-error' : ''}
          />
          {errors.schoolName && <span className="auth-error">{errors.schoolName}</span>}
        </label>
      )}
    </>
  );
}
