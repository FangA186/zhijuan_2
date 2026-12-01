import { isValidAccountIdentifier } from '../../lib/authSession';

export interface AuthFormValues {
  identifier: string;
  password: string;
  name: string;
  accountType: 'teacher' | 'school';
  schoolName: string;
  stage: 'primary' | 'junior' | 'senior';
  agreed: boolean;
}

export type AuthFormErrors = Partial<Record<keyof AuthFormValues, string>>;

export const INITIAL_AUTH_VALUES: AuthFormValues = {
  identifier: '',
  password: '',
  name: '',
  accountType: 'teacher',
  schoolName: '',
  stage: 'junior',
  agreed: true,
};

export function validateAuthForm(mode: 'login' | 'register', values: AuthFormValues): AuthFormErrors {
  const next: AuthFormErrors = {};
  if (!isValidAccountIdentifier(values.identifier)) {
    next.identifier = '请输入有效的 11 位手机号或邮箱';
  }
  if (mode === 'login') {
    if (values.password.trim().length < 6) next.password = '请输入至少 6 位密码';
    return next;
  }
  if (!values.name.trim()) next.name = '请输入姓名或称呼';
  if (values.accountType === 'school' && !values.schoolName.trim()) {
    next.schoolName = '请输入学校或教研组名称';
  }
  if (values.password.trim().length < 8) next.password = '密码至少需要 8 位字符';
  if (!values.agreed) next.agreed = '请先勾选同意服务协议与隐私政策';
  return next;
}
