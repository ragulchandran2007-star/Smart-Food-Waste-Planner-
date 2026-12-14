import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, ArrowLeft, CheckCircle2, Eye, EyeOff, Leaf, Mail } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../components/AuthContext";
import { useToast } from "../components/ToastContext";

type AuthMode = "signin" | "otp" | "register";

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
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // 6-box OTP state
  const [otpEmail, setOtpEmail] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpDigits, setOtpDigits] = useState<string[]>(["", "", "", "", "", ""]);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [showSetPwd, setShowSetPwd] = useState(false);
  const [newPasswordAfterOtp, setNewPasswordAfterOtp] = useState("");
  const otpInputsRef = useRef<Array<HTMLInputElement | null>>([]);

  // Register state
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regConfirm, setRegConfirm] = useState("");
  const [regRole, setRegRole] = useState<"manager" | "viewer">("manager");

  // Google local fallback
  const [googlePromptOpen, setGooglePromptOpen] = useState(false);
  const [googleEmail, setGoogleEmail] = useState("");
  const [googleName, setGoogleName] = useState("");
  const googleBtnRef = useRef<HTMLDivElement | null>(null);
  const globeCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const { login, register, verifyOtp, googleSignIn } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const [googleClientId, setGoogleClientId] = useState<string>(
    (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined) ?? ""
  );
  const [gsiReady, setGsiReady] = useState(false);

  useEffect(() => {
    if (googleClientId) return;
    fetch("/api/v1/auth/config")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.google_client_id) {
          setGoogleClientId(data.google_client_id);
        }
      })
      .catch(() => {});
  }, [googleClientId]);

  useEffect(() => {
    setFormError(null);
  }, [mode]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = setTimeout(() => setResendCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [resendCooldown]);

  // Animated 3D dotted globe on the dark left panel
  useEffect(() => {
    const canvas = globeCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    let width = (canvas.width = canvas.parentElement?.clientWidth || 600);
    let height = (canvas.height = canvas.parentElement?.clientHeight || 700);

    const dots: Array<{ lat: number; lon: number }> = [];
    for (let i = 0; i < 420; i++) {
      const lat = Math.acos(1 - (2 * (i + 0.5)) / 420) - Math.PI / 2;
      const lon = Math.PI * (1 + Math.sqrt(5)) * i;
      dots.push({ lat, lon });
    }

    let angle = 0;
    let rafId = 0;

    const onResize = () => {
      if (!canvas.parentElement) return;
      width = canvas.width = canvas.parentElement.clientWidth;
      height = canvas.height = canvas.parentElement.clientHeight;
    };
    window.addEventListener("resize", onResize);

    const draw = () => {
      angle += 0.0035;
      ctx.clearRect(0, 0, width, height);

      const cx = width * 0.52;
      const cy = height * 0.44;
      const r = Math.min(width, height) * 0.36;

      const glow = ctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r * 1.25);
      glow.addColorStop(0, "rgba(22, 163, 74, 0.14)");
      glow.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, width, height);

      for (const d of dots) {
        const x3d = Math.cos(d.lat) * Math.cos(d.lon + angle);
        const y3d = Math.sin(d.lat);
        const z3d = Math.cos(d.lat) * Math.sin(d.lon + angle);

        if (z3d > -0.2) {
          const px = cx + x3d * r;
          const py = cy + y3d * r;
          const depth = (z3d + 1) / 2;
          ctx.fillStyle = depth > 0.72 ? `rgba(52, 211, 153, ${depth * 0.75})` : `rgba(148, 163, 184, ${depth * 0.45})`;
          ctx.beginPath();
          ctx.arc(px, py, 1.0 + depth * 1.1, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      if (!prefersReducedMotion) {
        rafId = requestAnimationFrame(draw);
      }
    };
    draw();

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onResize);
    };
  }, []);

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

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);
    try {
      await login(username, password);
      addToast("Welcome back!");
      navigate("/");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Invalid credentials";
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
      await register(regEmail, regName, regPassword, regRole);
      addToast(`Account created for ${regEmail}`);
      navigate("/");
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
      {/* Left Dark Hero Panel (50% desktop) */}
      <div className="relative lg:w-1/2 min-h-[240px] lg:min-h-screen bg-[#070B14] text-white overflow-hidden flex flex-col justify-between p-8 lg:p-12">
        <canvas ref={globeCanvasRef} className="absolute inset-0 w-full h-full pointer-events-none" aria-hidden="true" />

        <div className="relative z-10 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="text-xl font-extrabold tracking-tight">SC</span>
            <span className="h-5 w-5 rounded-xs bg-[#16A34A] inline-flex items-center justify-center">
              <Leaf className="h-3.5 w-3.5 text-white" />
            </span>
          </div>
          <button
            onClick={() => navigate("/")}
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to App
          </button>
        </div>

        <div className="relative z-10 max-w-md pt-8 lg:pt-0">
          <div className="text-lg text-slate-300 font-medium">Welcome to</div>
          <h1 className="text-3xl lg:text-4xl font-extrabold tracking-tight mt-1">Smart Canteen Planner</h1>
          <p className="text-sm text-slate-400 mt-3 leading-relaxed">
            ML-05 Demand Forecasting &amp; Newsvendor Decision Analytics for zero-waste campus kitchens.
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
                <h2 className="text-2xl font-bold tracking-tight text-slate-900">Welcome back!</h2>
                <h3 className="text-2xl font-bold tracking-tight text-slate-900">Login to your account</h3>
                <p className="text-sm text-slate-500 mt-2">It&apos;s nice to see you again. Ready to plan today&apos;s prep?</p>
              </div>

              <form onSubmit={handleSignIn} className="space-y-4">
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Your username or email"
                  className="w-full px-4 py-3 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#16A34A]/30 focus:border-[#16A34A]"
                />
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Your password"
                    className="w-full px-4 py-3 pr-11 rounded-lg border border-slate-300 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#16A34A]/30 focus:border-[#16A34A]"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute right-3 top-3 text-slate-400 hover:text-slate-600"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold shadow-xs transition-colors disabled:opacity-50"
                >
                  {submitting ? "Signing in..." : "Log In"}
                </button>

                <div className="flex items-center justify-between text-xs text-slate-600 pt-1">
                  <label className="inline-flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={rememberMe}
                      onChange={(e) => setRememberMe(e.target.checked)}
                      className="rounded border-slate-300 accent-slate-900"
                    />
                    <span>Remember me</span>
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setMode("otp");
                      setOtpSent(false);
                    }}
                    className="text-blue-600 hover:underline font-medium"
                  >
                    Forgot password? (Use OTP)
                  </button>
                </div>
              </form>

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
                ) : !googlePromptOpen ? (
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
                    <div className="font-semibold text-slate-800">Continue with Google Email (Local Dev Mode)</div>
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
                )}

                <button
                  type="button"
                  onClick={() => {
                    setMode("otp");
                    setOtpSent(false);
                  }}
                  className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-sm font-semibold text-slate-800 transition-colors"
                >
                  <Mail className="h-4 w-4 text-slate-600" />
                  Sign in with Email OTP
                </button>
              </div>

              <div className="text-center text-xs text-slate-600 pt-2">
                Don&apos;t have an account?{" "}
                <button type="button" onClick={() => setMode("register")} className="text-blue-600 hover:underline font-semibold">
                  Sign up
                </button>
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-center gap-3 text-[11px] text-slate-500">
                <span>Quick Demo:</span>
                <button
                  type="button"
                  onClick={async () => {
                    await login("manager", "canteen-manager-demo");
                    addToast("Signed in as Demo Manager");
                    navigate("/");
                  }}
                  className="font-semibold text-[#16A34A] hover:underline"
                >
                  Manager
                </button>
                <span>·</span>
                <button
                  type="button"
                  onClick={async () => {
                    await login("viewer", "canteen-viewer-demo");
                    addToast("Signed in as Demo Viewer");
                    navigate("/");
                  }}
                  className="font-semibold text-slate-700 hover:underline"
                >
                  Viewer
                </button>
              </div>
            </>
          )}

          {mode === "otp" && (
            <div className="space-y-5">
              <div>
                <h2 className="text-2xl font-bold tracking-tight">Email OTP Verification</h2>
                <p className="text-sm text-slate-500 mt-1">Sign in securely with a 6-digit verification code.</p>
              </div>

              {showSetPwd ? (
                <form onSubmit={handleSetPassword} className="space-y-4">
                  <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 flex items-center gap-2 text-xs text-emerald-900">
                    <CheckCircle2 className="h-4 w-4 text-[#16A34A] shrink-0" />
                    <span>Email verified! Optionally create a password (8+ chars, letter + number).</span>
                  </div>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={newPasswordAfterOtp}
                    onChange={(e) => setNewPasswordAfterOtp(e.target.value)}
                    placeholder="Create password (min 8 chars, letter + number)"
                    className="w-full px-4 py-3 rounded-lg border border-slate-300 text-sm"
                  />
                  <div className="flex gap-2">
                    <button type="button" onClick={() => navigate("/")} className="px-4 py-2.5 rounded-lg border border-slate-300 text-sm">
                      Skip
                    </button>
                    <button type="submit" disabled={submitting} className="flex-1 py-2.5 rounded-lg bg-[#16A34A] text-white text-sm font-semibold">
                      Save Password &amp; Continue
                    </button>
                  </div>
                </form>
              ) : !otpSent ? (
                <form onSubmit={handleRequestOtp} className="space-y-4">
                  <input
                    type="email"
                    required
                    value={otpEmail}
                    onChange={(e) => setOtpEmail(e.target.value)}
                    placeholder="Enter your email address"
                    className="w-full px-4 py-3 rounded-lg border border-slate-300 text-sm"
                  />
                  <button type="submit" disabled={submitting} className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold">
                    {submitting ? "Sending..." : "Send 6-Digit OTP"}
                  </button>
                </form>
              ) : (
                <div className="space-y-4">
                  <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900">
                    We sent a 6-digit verification code to <strong>{otpEmail}</strong>. Please check your inbox.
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
                    {submitting ? "Verifying..." : "Verify OTP & Log In"}
                  </button>
                  <div className="text-center text-xs text-slate-500">
                    {resendCooldown > 0 ? (
                      <span>Resend OTP in {resendCooldown}s</span>
                    ) : (
                      <button type="button" onClick={sendOtp} className="text-blue-600 hover:underline font-semibold">
                        Resend OTP
                      </button>
                    )}
                  </div>
                </div>
              )}

              <button type="button" onClick={() => setMode("signin")} className="text-xs text-blue-600 hover:underline font-medium">
                ← Back to password login
              </button>
            </div>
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
                <input
                  type="password"
                  required
                  minLength={8}
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder="Create Password (8+ chars, letter + number)"
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-300 text-sm"
                />
                <div className="flex gap-3 text-[11px]">
                  <span className={pwdLongEnough ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ 8+ chars</span>
                  <span className={pwdHasLetter ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ Letter</span>
                  <span className={pwdHasNumber ? "text-[#16A34A] font-semibold" : "text-slate-400"}>✓ Number</span>
                </div>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={regConfirm}
                  onChange={(e) => setRegConfirm(e.target.value)}
                  placeholder="Confirm Password"
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-300 text-sm"
                />
                <select
                  value={regRole}
                  onChange={(e) => setRegRole(e.target.value as "manager" | "viewer")}
                  className="w-full px-4 py-2.5 rounded-lg border border-slate-300 bg-white text-sm"
                >
                  <option value="manager">Manager Role (Full Access)</option>
                  <option value="viewer">Viewer Role (Read-Only)</option>
                </select>
                <button type="submit" disabled={submitting} className="w-full py-3 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-semibold">
                  {submitting ? "Creating account..." : "Create Account"}
                </button>
              </form>

              <div className="text-center text-xs text-slate-600">
                Already have an account?{" "}
                <button type="button" onClick={() => setMode("signin")} className="text-blue-600 hover:underline font-semibold">
                  Log in
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
