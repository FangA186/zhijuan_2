import { isValidAccountIdentifier, isValidMainlandPhone } from '../../lib/authSession';

export interface AuthFormValues {
  identifier: string;
  phone: string;
  code: string;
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
  phone: '',
  code: '',
  password: '',
  name: '',
  accountType: 'teacher',
  schoolName: '',
  stage: 'junior',
  agreed: true,
};

export function validateAuthForm(
  mode: 'login' | 'register',
  loginMethod: 'sms' | 'password',
  forgotMode: boolean,
  values: AuthFormValues,
): AuthFormErrors {
  const next: AuthFormErrors = {};
  if (forgotMode) {
    if (!isValidMainlandPhone(values.phone)) next.phone = '请输入有效的 11 位手机号';
    if (!/^\d{6}$/.test(values.code)) next.code = '请输入 6 位数字验证码';
    if (values.password.trim().length < 8) next.password = '新密码至少需要 8 位字符';
    return next;
  }
  if (mode === 'login') {
    if (loginMethod === 'password') {
      if (!isValidAccountIdentifier(values.identifier)) next.identifier = '请输入有效的手机号或邮箱';
      if (values.password.trim().length < 6) next.password = '请输入至少 6 位密码';
    } else {
      if (!isValidMainlandPhone(values.phone)) next.phone = '请输入有效的 11 位手机号';
      if (!/^\d{6}$/.test(values.code)) next.code = '请输入 6 位数字验证码';
    }
    return next;
  }
  if (!values.name.trim()) next.name = '请输入姓名或称呼';
  if (values.accountType === 'school' && !values.schoolName.trim()) {
    next.schoolName = '请输入学校或教研组名称';
  }
  if (!isValidMainlandPhone(values.phone)) next.phone = '请输入有效的 11 位手机号';
  if (!/^\d{6}$/.test(values.code)) next.code = '请输入 6 位数字验证码';
  if (values.password.trim().length < 8) next.password = '密码至少需要 8 位字符';
  if (!values.agreed) next.agreed = '请先勾选同意服务协议与隐私政策';
  return next;
}
