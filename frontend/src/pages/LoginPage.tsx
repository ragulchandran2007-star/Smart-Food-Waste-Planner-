import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Leaf, Lock, Mail } from "lucide-react";
import loginHeroImg from "../assets/login-hero.jpg";
import { api } from "../services/api";
import { useAuth } from "../components/AuthContext";
import { useToast } from "../components/ToastContext";

type AuthMode = "signin" | "register";
type SignInMethod = "password" | "otp";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (cfg: { client_id: string; callback: (resp: { credential: string }) => void }) => void;
          renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
        };
      };
    };
  }
}

export const LoginPage: React.FC = () => {
  const [mode, setMode] = useState<AuthMode>("signin");
  const [signInMethod, setSignInMethod] = useState<SignInMethod>("password");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Password sign-in state
  const [loginIdentifier, setLoginIdentifier] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [showLoginPassword, setShowLoginPassword] = useState(false);

  // 6-box OTP state
  const [otpEmail, setOtpEmail] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpDigits, setOtpDigits] = useState<string[]>(["", "", "", "", "", ""]);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [showSetPwd, setShowSetPwd] = useState(false);
  const [newPasswordAfterOtp, setNewPasswordAfterOtp] = useState("");
  const [showNewPwdAfterOtp, setShowNewPwdAfterOtp] = useState(false);
  const otpInputsRef = useRef<Array<HTMLInputElement | null>>([]);

  // Register state
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [showRegPassword, setShowRegPassword] = useState(false);
  const [regConfirm, setRegConfirm] = useState("");
  const [showRegConfirm, setShowRegConfirm] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  // Google local fallback
  const [googlePromptOpen, setGooglePromptOpen] = useState(false);
  const [googleEmail, setGoogleEmail] = useState("");
  const [googleName, setGoogleName] = useState("");
  const googleBtnRef = useRef<HTMLDivElement | null>(null);

  const { login, register, verifyOtp, googleSignIn } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const [googleClientId, setGoogleClientId] = useState<string>(
    (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined) ?? ""
  );
  const [gsiReady, setGsiReady] = useState(false);

  useEffect(() => {
    fetch("/api/v1/auth/config")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.google_client_id && !googleClientId) {
          setGoogleClientId(data.google_client_id);
        }
        setDemoMode(Boolean(data?.demo_mode));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    setFormError(null);
  }, [mode, signInMethod]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = setTimeout(() => setResendCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [resendCooldown]);

  useEffect(() => {
    if (mode !== "signin" || !googleClientId) return;
    const scriptId = "google-gsi-script";
    const initGsi = () => {
      if (window.google?.accounts?.id && googleBtnRef.current) {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: async (resp) => {
            try {
              await googleSignIn({ id_token: resp.credential });
              addToast("Signed in with Google");
              navigate("/");
            } catch (e: unknown) {
              const msg = e instanceof Error ? e.message : "Google Sign-In failed";
              setFormError(msg);
              addToast(msg, "error");
            }
          },
        });
        googleBtnRef.current.innerHTML = "";
        window.google.accounts.id.renderButton(googleBtnRef.current, {
          theme: "outline",
          size: "large",
          text: "continue_with",
          width: 380,
        });
        setGsiReady(true);
      }
    };

    if (!document.getElementById(scriptId)) {
      const s = document.createElement("script");
      s.id = scriptId;
      s.src = "https://accounts.google.com/gsi/client";
      s.async = true;
      s.defer = true;
      s.onload = initGsi;
      document.body.appendChild(s);
    } else {
      initGsi();
    }
  }, [mode, googleClientId]);

  const handlePasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await login(loginIdentifier.trim(), loginPassword);
      addToast("Signed in successfully");
      navigate("/");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Sign in failed";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const sendOtp = async () => {
    setFormError(null);
    setSubmitting(true);
    try {
      const res = await api.requestOtp(otpEmail, "login");
      setOtpSent(true);
      setOtpDigits(["", "", "", "", "", ""]);
      setResendCooldown(45);
      addToast(res.message);
      setTimeout(() => otpInputsRef.current[0]?.focus(), 50);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to send OTP";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    await sendOtp();
  };

  const submitOtpCode = async (code: string) => {
    setFormError(null);
    setSubmitting(true);
    try {
      await verifyOtp(otpEmail, code);
      addToast(`Verified ${otpEmail}`);
      setShowSetPwd(true);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Invalid OTP";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOtpDigitChange = (idx: number, val: string) => {
    const clean = val.replace(/\D/g, "");
    if (!clean) {
      const next = [...otpDigits];
      next[idx] = "";
      setOtpDigits(next);
      return;
    }
    if (clean.length > 1) {
      const chars = clean.slice(0, 6).split("");
      const next = ["", "", "", "", "", ""];
      chars.forEach((c, i) => {
        next[i] = c;
      });
      setOtpDigits(next);
      if (chars.length === 6) {
        submitOtpCode(next.join(""));
      } else {
        otpInputsRef.current[Math.min(5, chars.length)]?.focus();
      }
      return;
    }
    const next = [...otpDigits];
    next[idx] = clean;
    setOtpDigits(next);
    if (idx < 5) {
      otpInputsRef.current[idx + 1]?.focus();
    }
    if (next.every((d) => d.length === 1)) {
      submitOtpCode(next.join(""));
    }
  };

  const handleOtpKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !otpDigits[idx] && idx > 0) {
      otpInputsRef.current[idx - 1]?.focus();
    }
  };

  const handleSetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await api.setPassword(newPasswordAfterOtp);
      addToast("Password saved! Redirecting...");
      navigate("/");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to save password";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (regPassword !== regConfirm) {
      setFormError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register(regEmail, regName, regPassword);
      addToast(`Account created for ${regEmail}. Please verify your email via OTP.`);
      setOtpEmail(regEmail);
      setLoginIdentifier(regEmail);
      setMode("signin");
      setSignInMethod("otp");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Registration failed";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoGoogle = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await googleSignIn({ demo_email: googleEmail, demo_name: googleName || undefined });
      addToast(`Signed in with Google (${googleEmail})`);
      navigate("/");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Google Sign-In failed";
      setFormError(msg);
      addToast(msg, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const pwdHasLetter = /[a-zA-Z]/.test(regPassword);
  const pwdHasNumber = /\d/.test(regPassword);
  const pwdLongEnough = regPassword.length >= 8;

  return (
    <div className="min-h-screen w-full flex flex-col lg:flex-row bg-white">
      {/* Left High-Definition Hero Panel (50% desktop) */}
      <div className="relative lg:w-1/2 min-h-[260px] lg:min-h-screen bg-[#070B14] text-white overflow-hidden flex flex-col justify-between p-8 lg:p-12">
        <img
          src={loginHeroImg}
          alt="Smart Canteen Food Waste Planner sustainable kitchen harvest illustration"
          className="absolute inset-0 w-full h-full object-cover"
        />
        <div
          className="absolute inset-0 bg-gradient-to-t from-[#070B14]/90 via-[#070B14]/35 to-[#070B14]/55 pointer-events-none"
          aria-hidden="true"
        />

        <div className="relative z-10 flex items-center">
          <div className="flex items-center gap-2.5">
            <span className="text-xl font-extrabold tracking-tight">SC</span>
            <span className="h-5 w-5 rounded-xs bg-[#16A34A] inline-flex items-center justify-center">
              <Leaf className="h-3.5 w-3.5 text-white" />
            </span>
          </div>
        </div>

        <div className="relative z-10 max-w-md pt-8 lg:pt-0">
          <div className="text-lg text-slate-300 font-medium">Welcome to</div>
          <h1 className="text-3xl lg:text-4xl font-extrabold tracking-tight mt-1">Smart Food Waste Planner</h1>
          <p className="text-sm text-slate-400 mt-3 leading-relaxed">
            Cost-balanced demand forecasting &amp; prep planning for sustainable campus kitchens.
          </p>
        </div>
      </div>

      {/* Right Crisp White Auth Form Panel (50% desktop) */}
      <div className="lg:w-1/2 flex-1 flex items-center justify-center p-6 sm:p-12 bg-white text-slate-900">
        <div className="w-full max-w-md space-y-5">
          {formError && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 flex items-start gap-2 text-xs text-red-800" role="alert">
              <AlertCircle className="h-4 w-4 text-[#DC2626] shrink-0 mt-0.5" />
              <span>{formError}</span>
            </div>
          )}

          {mode === "signin" && (
            <>
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-slate-900">Sign in to your account</h2>
                <p className="text-sm text-slate-500 mt-1.5">
                  Sign in with your password, a 6-digit email code, or Google.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-slate-100 border border-slate-200" role="tablist" aria-label="Sign in method">
                <button
                  type="button"
                  role="tab"
                  aria-selected={signInMethod === "password"}
                  onClick={() => setSignInMethod("password")}
                  className={`py-2 px-3 rounded-md text-xs font-semibold transition-colors ${
                    signInMethod === "password"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Password
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={signInMethod === "otp"}
                  onClick={() => setSignInMethod("otp")}
                  className={`py-2 px-3 rounded-md text-xs font-semibold transition-colors ${
                    signInMethod === "otp"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Email OTP
                </button>
              </div>

              {signInMethod === "password" ? (
                <form onSubmit={handlePasswordLogin} className="space-y-3.5">
                  <div className="relative">
                    <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                    <input
                      type="text"
                      required
                      autoComplete="username"
                      aria-label="Email or username"
                      value={loginIdentifier}
                      onChange={(e) => setLoginIdentifier(e.target.value)}
                      placeholder="Email address or username"
                      className="w-full pl-10 pr-4 py-3 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#16A34A]/30 focus:border-[#16A34A]"
                    />
                  </div>
                  <div className="relative">
                    <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                    <input
                      type={showLoginPassword ? "text" : "password"}
                      required
                      autoComplete="current-password"
                      aria-label="Password"
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      placeholder="Password"
                      className="w-full pl-10 pr-10 py-3 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#16A34A]/30 focus:border-[#16A34A]"
                    />
                    <button
                      type="button"
                      onClick={() => setShowLoginPassword((s) => !s)}
                      aria-label={showLoginPassword ? "Hide password" : "Show password"}
                      className="absolute right-3 top-3 text-slate-400 hover:text-slate-700"
                    >
                      {showLoginPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  <div className="flex justify-end text-xs text-slate-600">
                    <span>
                      Don&apos;t have an account?{" "}
                      <button
                        type="button"
                        onClick={() => setMode("register")}
                        className="text-blue-600 hover:underline font-semibold"
                      >
                        Sign up
                      </button>
                    </span>
                  </div>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold shadow-xs transition-colors disabled:opacity-50"
                  >
                    {submitting ? "Signing in..." : "Sign In"}
                  </button>
                </form>
              ) : showSetPwd ? (
                <form onSubmit={handleSetPassword} className="space-y-4">
                  <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 flex items-center gap-2 text-xs text-emerald-900">
                    <CheckCircle2 className="h-4 w-4 text-[#16A34A] shrink-0" />
                    <span>Email verified! Optionally create a password (8+ chars, letter + number).</span>
                  </div>
                  <div className="relative">
                    <input
                      type={showNewPwdAfterOtp ? "text" : "password"}
                      required
                      minLength={8}
                      value={newPasswordAfterOtp}
                      onChange={(e) => setNewPasswordAfterOtp(e.target.value)}
                      placeholder="Create password (min 8 chars, letter + number)"
                      className="w-full px-4 pr-10 py-3 rounded-lg border border-slate-300 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewPwdAfterOtp((s) => !s)}
                      aria-label={showNewPwdAfterOtp ? "Hide password" : "Show password"}
                      className="absolute right-3 top-3 text-slate-400 hover:text-slate-700"
                    >
                      {showNewPwdAfterOtp ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  <button type="submit" disabled={submitting} className="w-full py-2.5 rounded-lg bg-[#16A34A] text-white text-sm font-semibold">
                    Save Password &amp; Continue
                  </button>
                </form>
              ) : !otpSent ? (
                <form onSubmit={handleRequestOtp} className="space-y-4">
                  <div className="relative">
                    <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                    <input
                      type="email"
                      required
                      value={otpEmail}
                      onChange={(e) => setOtpEmail(e.target.value)}
                      placeholder="you@campus.edu"
                      className="w-full pl-10 pr-4 py-3 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#16A34A]/30 focus:border-[#16A34A]"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold shadow-xs transition-colors disabled:opacity-50"
                  >
                    {submitting ? "Sending verification code..." : "Send Verification Code"}
                  </button>
                </form>
              ) : (
                <div className="space-y-4">
                  <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900">
                    We sent a 6-digit verification code to <strong>{otpEmail}</strong>. Please check your inbox (and spam/junk folder).
                  </div>
                  <div className="flex justify-between gap-2" aria-label="6-digit OTP inputs">
                    {otpDigits.map((digit, i) => (
                      <input
                        key={i}
                        ref={(el) => {
                          otpInputsRef.current[i] = el;
                        }}
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        value={digit}
                        onChange={(e) => handleOtpDigitChange(i, e.target.value)}
                        onKeyDown={(e) => handleOtpKeyDown(i, e)}
                        aria-label={`OTP digit ${i + 1}`}
                        className="w-11 h-12 rounded-lg border border-slate-300 text-center font-mono text-lg font-bold focus:outline-none focus:ring-2 focus:ring-[#16A34A]/40 focus:border-[#16A34A]"
                      />
                    ))}
                  </div>
                  <button
                    type="button"
                    disabled={submitting || otpDigits.some((d) => !d)}
                    onClick={() => submitOtpCode(otpDigits.join(""))}
                    className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold disabled:opacity-50"
                  >
                    {submitting ? "Verifying..." : "Verify Code & Sign In"}
                  </button>
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <button
                      type="button"
                      onClick={() => {
                        setOtpSent(false);
                        setOtpDigits(["", "", "", "", "", ""]);
                      }}
                      className="text-blue-600 hover:underline font-medium"
                    >
                      Change email
                    </button>
                    {resendCooldown > 0 ? (
                      <span>Resend code in {resendCooldown}s</span>
                    ) : (
                      <button type="button" onClick={sendOtp} className="text-blue-600 hover:underline font-semibold">
                        Resend code
                      </button>
                    )}
                  </div>
                </div>
              )}

              <div className="relative flex py-1 items-center">
                <div className="flex-grow border-t border-slate-200" />
                <span className="shrink mx-3 text-xs text-slate-400">or</span>
                <div className="flex-grow border-t border-slate-200" />
              </div>

              <div className="space-y-3">
                {googleClientId ? (
                  <div className="space-y-2">
                    <div ref={googleBtnRef} className="flex justify-center min-h-[40px]" />
                    {!gsiReady && (
                      <div className="text-center text-xs text-slate-400">
                        Loading Google Sign-In...
                      </div>
                    )}
                  </div>
                ) : demoMode ? (
                  !googlePromptOpen ? (
                    <button
                      type="button"
                      onClick={() => setGooglePromptOpen(true)}
                      className="w-full flex items-center justify-center gap-2.5 py-2.5 px-4 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-sm font-semibold text-slate-800 transition-colors"
                    >
                      <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                        <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z" />
                        <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z" />
                        <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z" />
                        <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z" />
                      </svg>
                      Continue with Google
                    </button>
                  ) : (
                    <form onSubmit={handleDemoGoogle} className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-2.5 text-xs">
                      <div className="font-semibold text-slate-800">Continue with Google Email (Demo Mode)</div>
                      <input
                        type="email"
                        required
                        value={googleEmail}
                        onChange={(e) => setGoogleEmail(e.target.value)}
                        placeholder="your.name@gmail.com"
                        className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-slate-900"
                      />
                      <input
                        type="text"
                        value={googleName}
                        onChange={(e) => setGoogleName(e.target.value)}
                        placeholder="Full Name (optional)"
                        className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-slate-900"
                      />
                      <div className="flex gap-2">
                        <button type="button" onClick={() => setGooglePromptOpen(false)} className="px-3 py-2 rounded-lg border border-slate-300 bg-white">
                          Cancel
                        </button>
                        <button type="submit" disabled={submitting} className="flex-1 py-2 rounded-lg bg-[#16A34A] text-white font-semibold">
                          {submitting ? "Signing in..." : "Sign in with Google Email"}
                        </button>
                      </div>
                    </form>
                  )
                ) : null}
              </div>

              <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center justify-center gap-3 text-[11px] text-slate-400">
                <a href="/privacy" className="hover:underline">Privacy (Draft)</a>
                <span>·</span>
                <a href="/terms" className="hover:underline">Terms (Draft)</a>
                <span>·</span>
                <a href="/food-safety" className="hover:underline">Food-Safety Disclaimer (Draft)</a>
              </div>
            </>
          )}

          {mode === "register" && (
            <div className="space-y-4">
              <div>
                <h2 className="text-2xl font-bold tracking-tight">Create your account</h2>
                <p className="text-sm text-slate-500 mt-1">Register with your email and create a strong password.</p>
              </div>

              <form onSubmit={handleRegister} className="space-y-3.5">
                <input
                  type="text"
                  required
                  minLength={2}
                  value={regName}
                  onChange={(e) => setRegName(e.target.value)}
                  placeholder="Full Name"
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-300 text-sm"
                />
                <input
                  type="email"
                  required
                  value={regEmail}
                  onChange={(e) => setRegEmail(e.target.value)}
                  placeholder="Email Address"
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-300 text-sm"
                />
                <div className="relative">
                  <input
                    type={showRegPassword ? "text" : "password"}
                    required
                    minLength={8}
                    value={regPassword}
                    onChange={(e) => setRegPassword(e.target.value)}
                    placeholder="Create Password (8+ chars, letter + number)"
                    className="w-full px-4 pr-10 py-2.5 rounded-lg border border-slate-300 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowRegPassword((s) => !s)}
                    aria-label={showRegPassword ? "Hide password" : "Show password"}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-700"
                  >
                    {showRegPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                <div className="flex gap-3 text-[11px]">
                  <span className={pwdLongEnough ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ 8+ chars</span>
                  <span className={pwdHasLetter ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ Letter</span>
                  <span className={pwdHasNumber ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ Number</span>
                </div>
                <div className="relative">
                  <input
                    type={showRegConfirm ? "text" : "password"}
                    required
                    minLength={8}
                    value={regConfirm}
                    onChange={(e) => setRegConfirm(e.target.value)}
                    placeholder="Confirm Password"
                    className="w-full px-4 pr-10 py-2.5 rounded-lg border border-slate-300 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowRegConfirm((s) => !s)}
                    aria-label={showRegConfirm ? "Hide confirm password" : "Show confirm password"}
                    className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-700"
                  >
                    {showRegConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                <button type="submit" disabled={submitting} className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold">
                  {submitting ? "Creating account..." : "Create Account"}
                </button>
              </form>

              <div className="text-center text-xs text-slate-600">
                Already have an account?{" "}
                <button type="button" onClick={() => { setMode("signin"); setSignInMethod("password"); }} className="text-blue-600 hover:underline font-semibold">
                  Sign in
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
