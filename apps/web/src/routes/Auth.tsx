import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { type UserRole } from '../lib/api';

type Tab = 'signin' | 'create';
type Role = 'student' | 'teacher' | 'admin';

export function Auth() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login, register } = useAuth();
  const initialTab: Tab = searchParams.get('tab') === 'create' ? 'create' : 'signin';
  const nextRoute = searchParams.get('next');

  const [tab, setTab] = useState<Tab>(initialTab);
  const [role, setRole] = useState<Role>('student');
  const [showPassword, setShowPassword] = useState(false);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [code, setCode] = useState('');
  const [institutionName, setInstitutionName] = useState('');
  const [keepSignedIn, setKeepSignedIn] = useState(true);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validateEmailOrMatric = (raw: string): string | null => {
    const val = raw.trim();
    if (!val) return 'Enter your school email or matric / admission number';
    const isEmail = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(val);
    const isMatric = /^[A-Za-z0-9][A-Za-z0-9/_-]{3,31}$/.test(val);
    if (!isEmail && !isMatric) {
      return 'Enter a valid school email (e.g. you@school.edu.ng) or matric number (e.g. 2025/16/16/0416)';
    }
    return null;
  };

  const validatePassword = (raw: string, requireComplexity = false): string | null => {
    if (!raw) return 'Enter your password';
    if (raw.length < 8) return 'Password must be at least 8 characters';
    if (requireComplexity && (!/[A-Za-z]/.test(raw) || !/\d/.test(raw))) {
      return 'Password must include at least one letter and one number';
    }
    return null;
  };

  const routeAfterAuth = (userRole: UserRole) => {
    if (nextRoute && !nextRoute.startsWith('/auth')) {
      navigate(nextRoute);
      return;
    }
    if (userRole === 'TEACHER') navigate('/teacher');
    else if (userRole === 'ADMIN') navigate('/admin');
    else navigate('/app');
  };

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    const nextErrors: Record<string, string> = {};
    const emailErr = validateEmailOrMatric(email);
    if (emailErr) nextErrors.email = emailErr;
    const passErr = validatePassword(password, false);
    if (passErr) nextErrors.password = passErr;

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    setIsSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      setIsSubmitting(false);
      routeAfterAuth(user.role);
    } catch (err) {
      setIsSubmitting(false);
      const apiErr = err as Error;
      setErrors({
        form:
          apiErr.message ||
          'Sign in failed. Check your email / matric number and password and try again.',
      });
    }
  };

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    const nextErrors: Record<string, string> = {};

    const trimmedName = fullName.trim();
    if (!trimmedName || trimmedName.length < 3 || !trimmedName.includes(' ')) {
      nextErrors.fullName = 'Enter your full name (first and last name)';
    }

    const emailErr = validateEmailOrMatric(email);
    if (emailErr) nextErrors.email = emailErr;

    const passErr = validatePassword(password, true);
    if (passErr) nextErrors.password = passErr;

    const trimmedCode = code.trim();
    if (trimmedCode && !/^[A-Za-z0-9-]{4,24}$/.test(trimmedCode)) {
      nextErrors.code = 'Enter a valid code (4–24 letters, numbers, or hyphens)';
    }

    const trimmedInst = institutionName.trim();
    if (trimmedInst.length > 120) {
      nextErrors.institutionName = 'Institution name must be at most 120 characters';
    }

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      return;
    }

    setErrors({});
    const [firstName, ...restNames] = trimmedName.split(/\s+/);
    const lastName = restNames.join(' ') || 'User';
    setIsSubmitting(true);
    try {
      const user = await register({
        email: email.trim(),
        password,
        firstName: firstName!,
        lastName,
        role: role.toUpperCase() as UserRole,
        classCode: role === 'student' && trimmedCode ? trimmedCode : undefined,
        institutionName:
          (role === 'teacher' || role === 'admin') && trimmedInst ? trimmedInst : undefined,
      });
      setIsSubmitting(false);
      routeAfterAuth(user.role);
    } catch (err) {
      setIsSubmitting(false);
      const apiErr = err as Error;
      setErrors({
        form: apiErr.message || 'Could not create account. Check your details and try again.',
      });
    }
  };

  const getCodeFieldLabel = () => {
    if (role === 'student') return 'Class code';
    if (role === 'teacher') return 'Department invite code';
    return 'Institution setup code';
  };

  const getCodePlaceholder = () => {
    if (role === 'student') return 'PHY-SS3-655Q';
    if (role === 'teacher') return 'DEPT-PHY-2026';
    return 'INST-SCH-2026';
  };

  const handleOAuthNotice = (provider: 'Google' | 'School SSO') => {
    setErrors({
      form: `${provider} sign-in requires an institutional OAuth/SAML domain. Use your email or matric number and password above.`,
    });
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-2 bg-white text-[#0E1726]">
      {/* Left dark blueprint panel — faithful A2 minimalist pendulum showcase */}
      <div
        className="bg-[#08101E] text-[#E6EBF5] px-10 sm:px-14 xl:px-16 py-10 flex flex-col justify-between relative overflow-hidden"
        style={{
          backgroundImage:
            'linear-gradient(to right, rgba(30, 46, 74, 0.28) 1px, transparent 1px), linear-gradient(to bottom, rgba(30, 46, 74, 0.28) 1px, transparent 1px)',
          backgroundSize: '36px 36px',
        }}
      >
        {/* Top Brand */}
        <div>
          <Link to="/" className="inline-flex items-center gap-2.5">
            <img src="/illustrations/logo.svg" alt="" className="w-7 h-7 rounded-[7px]" />
            <span className="font-display font-bold text-base tracking-tight text-white">
              Vixir
            </span>
          </Link>
        </div>

        {/* Center Hero Graphic & Copy */}
        <div className="my-12 max-w-[420px]">
          <svg
            viewBox="0 0 260 170"
            className="w-[230px] h-auto mb-8"
            role="img"
            aria-label="Simple pendulum retort stand apparatus"
          >
            {/* Base plate */}
            <line x1="22" y1="154" x2="210" y2="154" stroke="#475569" strokeWidth="3.5" strokeLinecap="round" />
            {/* Vertical stand & horizontal clamp arm */}
            <line x1="42" y1="24" x2="42" y2="154" stroke="#475569" strokeWidth="4" strokeLinecap="round" />
            <line x1="38" y1="30" x2="132" y2="30" stroke="#475569" strokeWidth="4" strokeLinecap="round" />
            {/* Split cork clamp */}
            <rect x="115" y="25" width="14" height="10" rx="2" fill="#D97706" />
            {/* Dotted swing arc */}
            <path
              d="M 86 126 A 102 102 0 0 0 154 126"
              fill="none"
              stroke="#1E3A5F"
              strokeWidth="1.5"
              strokeDasharray="4 4"
            />
            {/* Swinging string & orange bob */}
            <g className="pendulum-swing" style={{ transformOrigin: '122px 35px' }}>
              <line x1="122" y1="35" x2="94" y2="128" stroke="#CBD5E1" strokeWidth="1.6" />
              <circle cx="94" cy="128" r="10.5" fill="#F97316" />
            </g>
          </svg>

          <h1 className="font-display text-3xl sm:text-[34px] font-bold tracking-tight text-white leading-tight mb-4">
            Your lab bench is ready.
          </h1>
          <p className="text-sm text-[#93A0B8] leading-relaxed mb-7">
            Real practicals in the browser — set up the apparatus, take your own readings, and get
            every step marked.
          </p>

          <ul className="space-y-3 text-sm text-[#C9D3E6]">
            <li className="flex items-start gap-2.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#F97316] mt-2 shrink-0" />
              <span>Physics, chemistry, electronics and engineering labs</span>
            </li>
            <li className="flex items-start gap-2.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#F97316] mt-2 shrink-0" />
              <span>Marked against your own data, WAEC and NECO style</span>
            </li>
            <li className="flex items-start gap-2.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#F97316] mt-2 shrink-0" />
              <span>Works offline once installed — free and open source</span>
            </li>
          </ul>
        </div>

        {/* Bottom Footer */}
        <p className="text-xs text-[#64748B]">
          Free and open source · Your data stays with your school
        </p>
      </div>

      {/* Right crisp white form panel */}
      <div className="bg-white flex items-center justify-center px-6 sm:px-10 py-10">
        <div className="w-full max-w-[390px]">
          <h2 className="font-display text-2xl font-bold text-[#0E1726]">
            {tab === 'create' ? 'Create your account' : 'Welcome back'}
          </h2>
          <p className="text-xs text-[#64748B] mt-1 mb-6">
            Free for every student, teacher and school.
          </p>

          {/* Segmented Tab Control */}
          <div
            role="tablist"
            aria-label="Authentication mode"
            className="bg-[#F1F5F9] p-1 rounded-xl grid grid-cols-2 mb-6"
          >
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'signin'}
              onClick={() => {
                setTab('signin');
                setErrors({});
              }}
              className={`py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                tab === 'signin'
                  ? 'bg-white text-[#0E1726] shadow-xs'
                  : 'text-[#64748B] hover:text-[#0E1726]'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === 'create'}
              onClick={() => {
                setTab('create');
                setErrors({});
              }}
              className={`py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                tab === 'create'
                  ? 'bg-white text-[#0E1726] shadow-xs'
                  : 'text-[#64748B] hover:text-[#0E1726]'
              }`}
            >
              Create account
            </button>
          </div>

          {tab === 'signin' ? (
            <form onSubmit={handleSignIn} noValidate className="space-y-4">
              <div>
                <label
                  htmlFor="signin-email"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  Email or matric number
                </label>
                <input
                  id="signin-email"
                  type="text"
                  aria-invalid={Boolean(errors.email)}
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (errors.email) setErrors((prev) => ({ ...prev, email: '' }));
                  }}
                  placeholder="you@school.edu.ng"
                  className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 ${
                    errors.email
                      ? 'border-[#C4321C] focus:ring-[#C4321C]'
                      : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                  }`}
                />
                {errors.email && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1.5">
                    {errors.email}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="signin-password"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id="signin-password"
                    type={showPassword ? 'text' : 'password'}
                    aria-invalid={Boolean(errors.password)}
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (errors.password) setErrors((prev) => ({ ...prev, password: '' }));
                    }}
                    placeholder="At least 8 characters"
                    className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 pr-10 ${
                      errors.password
                        ? 'border-[#C4321C] focus:ring-[#C4321C]'
                        : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#94A3B8] hover:text-[#0E1726] cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
                {errors.password && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1.5">
                    {errors.password}
                  </p>
                )}
              </div>

              <div className="flex items-center justify-between text-xs pt-0.5">
                <label className="inline-flex items-center gap-2 text-[#475467] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={keepSignedIn}
                    onChange={(e) => setKeepSignedIn(e.target.checked)}
                    className="rounded border-[#CBD5E1] text-[#2448D8] focus:ring-[#2448D8]"
                  />
                  <span>Keep me signed in</span>
                </label>
                <a
                  href="#forgot-password"
                  onClick={(e) => e.preventDefault()}
                  className="text-[#2448D8] hover:underline font-medium"
                >
                  Forgot password?
                </a>
              </div>

              {errors.form && (
                <p
                  role="alert"
                  className="text-xs font-semibold text-[#C4321C] bg-[#FEF2F2] border border-[#FECACA] rounded-xl px-3.5 py-2.5"
                >
                  {errors.form}
                </p>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full py-2.5 rounded-xl bg-[#2448D8] hover:bg-[#1B38B0] text-white text-sm font-semibold transition-colors cursor-pointer"
              >
                {isSubmitting ? 'Signing in...' : 'Sign in'}
              </button>
            </form>
          ) : (
            <form onSubmit={handleCreateAccount} noValidate className="space-y-4">
              {/* Compact Role Pills */}
              <div>
                <div className="text-xs font-semibold text-[#0E1726] mb-1.5">I am a</div>
                <div role="radiogroup" aria-label="Role" className="grid grid-cols-3 gap-2">
                  {(
                    [
                      { id: 'student', label: 'Student' },
                      { id: 'teacher', label: 'Teacher' },
                      { id: 'admin', label: 'Admin' },
                    ] as const
                  ).map((r) => {
                    const selected = role === r.id;
                    return (
                      <button
                        key={r.id}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        onClick={() => setRole(r.id)}
                        className={`py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                          selected
                            ? 'bg-[#EEF2FF] text-[#2448D8] border border-[#2448D8]'
                            : 'bg-white text-[#475467] border border-[#E2E8F0] hover:border-[#94A3B8]'
                        }`}
                      >
                        {r.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label
                  htmlFor="create-name"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  Full name
                </label>
                <input
                  id="create-name"
                  type="text"
                  aria-invalid={Boolean(errors.fullName)}
                  value={fullName}
                  onChange={(e) => {
                    setFullName(e.target.value);
                    if (errors.fullName) setErrors((prev) => ({ ...prev, fullName: '' }));
                  }}
                  placeholder="Adaeze Okafor"
                  className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 ${
                    errors.fullName
                      ? 'border-[#C4321C] focus:ring-[#C4321C]'
                      : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                  }`}
                />
                {errors.fullName && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1.5">
                    {errors.fullName}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="create-email"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  Email
                </label>
                <input
                  id="create-email"
                  type="text"
                  aria-invalid={Boolean(errors.email)}
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                    if (errors.email) setErrors((prev) => ({ ...prev, email: '' }));
                  }}
                  placeholder="you@school.edu.ng"
                  className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 ${
                    errors.email
                      ? 'border-[#C4321C] focus:ring-[#C4321C]'
                      : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                  }`}
                />
                {errors.email && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1.5">
                    {errors.email}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="create-code"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  {getCodeFieldLabel()}
                </label>
                <input
                  id="create-code"
                  type="text"
                  aria-invalid={Boolean(errors.code)}
                  value={code}
                  onChange={(e) => {
                    setCode(e.target.value);
                    if (errors.code) setErrors((prev) => ({ ...prev, code: '' }));
                  }}
                  placeholder={getCodePlaceholder()}
                  className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm font-mono text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 ${
                    errors.code
                      ? 'border-[#C4321C] focus:ring-[#C4321C]'
                      : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                  }`}
                />
                <p className="text-[11px] text-[#94A3B8] mt-1">
                  From your teacher. You can add it later.
                </p>
                {errors.code && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1">
                    {errors.code}
                  </p>
                )}
              </div>

              {(role === 'teacher' || role === 'admin') && (
                <div>
                  <label
                    htmlFor="create-institution"
                    className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                  >
                    School / Institution name
                  </label>
                  <input
                    id="create-institution"
                    type="text"
                    maxLength={120}
                    value={institutionName}
                    onChange={(e) => setInstitutionName(e.target.value)}
                    placeholder="e.g. King's College Lagos"
                    className="w-full px-3.5 py-2.5 bg-white border border-[#E2E8F0] rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#2448D8]"
                  />
                </div>
              )}

              <div>
                <label
                  htmlFor="create-password"
                  className="block text-xs font-semibold text-[#0E1726] mb-1.5"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id="create-password"
                    type={showPassword ? 'text' : 'password'}
                    aria-invalid={Boolean(errors.password)}
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (errors.password) setErrors((prev) => ({ ...prev, password: '' }));
                    }}
                    placeholder="At least 8 characters"
                    className={`w-full px-3.5 py-2.5 bg-white border rounded-xl text-sm text-[#0E1726] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 pr-10 ${
                      errors.password
                        ? 'border-[#C4321C] focus:ring-[#C4321C]'
                        : 'border-[#E2E8F0] focus:ring-[#2448D8]'
                    }`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#94A3B8] hover:text-[#0E1726] cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
                {errors.password && (
                  <p role="alert" className="text-xs font-medium text-[#C4321C] mt-1.5">
                    {errors.password}
                  </p>
                )}
              </div>

              {errors.form && (
                <p
                  role="alert"
                  className="text-xs font-semibold text-[#C4321C] bg-[#FEF2F2] border border-[#FECACA] rounded-xl px-3.5 py-2.5"
                >
                  {errors.form}
                </p>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full py-2.5 rounded-xl bg-[#2448D8] hover:bg-[#1B38B0] text-white text-sm font-semibold transition-colors cursor-pointer"
              >
                {isSubmitting ? 'Creating account...' : 'Create account'}
              </button>

              <p className="text-[11px] text-[#94A3B8] leading-relaxed">
                By continuing you agree to the Terms and Privacy Policy. Students under 18 are
                registered by their school.
              </p>
            </form>
          )}

          {/* OR Divider & Secondary OAuth Buttons */}
          <div className="relative my-5 flex items-center justify-center">
            <div className="border-t border-[#E2E8F0] w-full" />
            <span className="bg-white px-3 text-[11px] font-semibold tracking-wider uppercase text-[#94A3B8]">
              or
            </span>
            <div className="border-t border-[#E2E8F0] w-full" />
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => handleOAuthNotice('Google')}
              className="py-2.5 px-3 rounded-xl bg-white hover:bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-semibold text-[#0E1726] inline-flex items-center justify-center gap-2 transition-colors cursor-pointer"
            >
              <span className="font-bold text-[#EA4335]">G</span>
              <span>Google</span>
            </button>
            <button
              type="button"
              onClick={() => handleOAuthNotice('School SSO')}
              className="py-2.5 px-3 rounded-xl bg-white hover:bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-semibold text-[#0E1726] inline-flex items-center justify-center gap-2 transition-colors cursor-pointer"
            >
              <span>School SSO</span>
            </button>
          </div>

          {/* Just Looking Practice Box */}
          <div className="mt-5 p-4 rounded-xl bg-[#F8FAFC] border border-dashed border-[#CBD5E1]">
            <div className="text-xs font-bold text-[#0E1726]">Just looking?</div>
            <p className="text-xs text-[#64748B] mt-0.5">
              Try the pendulum lab without an account.
            </p>
            <Link
              to="/lab/physics/pendulum"
              className="inline-block mt-2 text-xs font-semibold text-[#2448D8] hover:underline"
            >
              Open a practice lab →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
