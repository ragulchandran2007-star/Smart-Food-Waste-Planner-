import React, { useEffect, useRef, useState } from "react";
import { X, Mail, KeyRound, UserPlus, CheckCircle2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";
import { Card } from "./ui";

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
}

type AuthTab = "signin" | "otp" | "register";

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

export const AuthModal: React.FC<AuthModalProps> = ({ open, onClose }) => {
  const [tab, setTab] = useState<AuthTab>("signin");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  // Email OTP state
  const [otpEmail, setOtpEmail] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const [devOtpPreview, setDevOtpPreview] = useState<string | null>(null);
  const [showSetPwdAfterOtp, setShowSetPwdAfterOtp] = useState(false);
  const [newPasswordAfterOtp, setNewPasswordAfterOtp] = useState("");

  // Create account / password state
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regConfirm, setRegConfirm] = useState("");
  const [regRole, setRegRole] = useState<"manager" | "viewer">("manager");

  // Google local email fallback state (when VITE_GOOGLE_CLIENT_ID is unset)
  const [googlePromptOpen, setGooglePromptOpen] = useState(false);
  const [googleEmail, setGoogleEmail] = useState("");
  const [googleName, setGoogleName] = useState("");
  const googleBtnRef = useRef<HTMLDivElement | null>(null);

  const { login, register, verifyOtp, googleSignIn } = useAuth();
  const { addToast } = useToast();

  const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined;

  useEffect(() => {
    if (!open || tab !== "signin" || !googleClientId) return;
    const scriptId = "google-gsi-script";
    const initGsi = () => {
      if (window.google?.accounts?.id && googleBtnRef.current) {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: async (resp) => {
            try {
              await googleSignIn({ id_token: resp.credential });
              addToast("Signed in with Google");
              onClose();
            } catch (e: unknown) {
              addToast(e instanceof Error ? e.message : "Google Sign-In failed", "error");
            }
          },
        });
        googleBtnRef.current.innerHTML = "";
        window.google.accounts.id.renderButton(googleBtnRef.current, {
          theme: "outline",
          size: "large",
          width: 320,
        });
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
  }, [open, tab, googleClientId]);

  if (!open) return null;

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await login(username, password);
      addToast("Signed in successfully");
      onClose();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Invalid credentials", "error");
    }
  };

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.requestOtp(otpEmail, "login");
      setOtpSent(true);
      setDevOtpPreview(res.dev_otp_preview || null);
      addToast(res.message);
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to send OTP", "error");
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await verifyOtp(otpEmail, otpCode);
      addToast(`Verified ${otpEmail}`);
      setShowSetPwdAfterOtp(true);
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Invalid OTP", "error");
    }
  };

  const handleSetPasswordAfterOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.setPassword(newPasswordAfterOtp);
      addToast("Password created! You can now sign in with email + password.");
      setShowSetPwdAfterOtp(false);
      onClose();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to set password", "error");
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (regPassword !== regConfirm) {
      addToast("Passwords do not match.", "error");
      return;
    }
    try {
      await register(regEmail, regName, regPassword, regRole);
      addToast(`Account created for ${regEmail}`);
      onClose();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Registration failed", "error");
    }
  };

  const handleDemoGoogle = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await googleSignIn({ demo_email: googleEmail, demo_name: googleName || undefined });
      addToast(`Signed in with Google (${googleEmail})`);
      setGooglePromptOpen(false);
      onClose();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Google Sign-In failed", "error");
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
      <Card className="max-w-md w-full p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-bold">Smart Canteen Account</h2>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Sign in with Google Email, Email OTP, or Create Password
            </p>
          </div>
          <button onClick={onClose} aria-label="Close sign in dialog">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* 3 Auth Tabs */}
        <div className="grid grid-cols-3 gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800/80 mb-4 text-xs font-medium">
          {[
            { id: "signin" as const, label: "Sign In", icon: KeyRound },
            { id: "otp" as const, label: "Email OTP", icon: Mail },
            { id: "register" as const, label: "Create Account", icon: UserPlus },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`flex items-center justify-center gap-1.5 py-2 rounded-lg transition-all ${
                  tab === t.id
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs font-semibold"
                    : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>

        {tab === "signin" && (
          <div className="space-y-4">
            {/* Google Sign-In */}
            {googleClientId ? (
              <div ref={googleBtnRef} className="flex justify-center" />
            ) : !googlePromptOpen ? (
              <button
                type="button"
                onClick={() => setGooglePromptOpen(true)}
                className="w-full flex items-center justify-center gap-2.5 py-2.5 px-4 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-semibold transition-colors"
              >
                <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                  <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z" />
                  <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z" />
                  <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z" />
                  <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z" />
                </svg>
                Continue with Google (Email ID)
              </button>
            ) : (
              <form onSubmit={handleDemoGoogle} className="p-3 rounded-xl border border-emerald-200 dark:border-emerald-800 bg-emerald-50/50 dark:bg-emerald-950/20 space-y-2 text-xs">
                <div className="font-semibold text-emerald-900 dark:text-emerald-200">
                  Google Email Sign-In (Local Dev Mode)
                </div>
                <input
                  type="email"
                  required
                  value={googleEmail}
                  onChange={(e) => setGoogleEmail(e.target.value)}
                  placeholder="your.name@gmail.com"
                  className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
                <input
                  type="text"
                  value={googleName}
                  onChange={(e) => setGoogleName(e.target.value)}
                  placeholder="Full Name (optional)"
                  className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                />
                <div className="flex gap-2">
                  <button type="button" onClick={() => setGooglePromptOpen(false)} className="px-3 py-1.5 rounded-lg border text-xs">Cancel</button>
                  <button type="submit" className="flex-1 py-1.5 rounded-lg bg-[#16A34A] text-white font-semibold">Sign in with Google Email</button>
                </div>
              </form>
            )}

            <div className="relative flex py-1 items-center">
              <div className="flex-grow border-t border-slate-200 dark:border-slate-800" />
              <span className="shrink mx-3 text-[11px] text-slate-400">or password</span>
              <div className="flex-grow border-t border-slate-200 dark:border-slate-800" />
            </div>

            <form onSubmit={handleSignIn} className="space-y-3 text-xs">
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Email address or username"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
              />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
              />
              <button type="submit" className="w-full py-2.5 rounded-xl bg-slate-900 dark:bg-[#16A34A] text-white font-semibold">
                Sign In
              </button>
            </form>

            <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
              <button
                type="button"
                onClick={async () => {
                  await login("manager", "canteen-manager-demo");
                  addToast("Signed in as Demo Manager");
                  onClose();
                }}
                className="px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-800 text-[11px] font-semibold"
              >
                One-Tap Demo Manager
              </button>
              <button
                type="button"
                onClick={async () => {
                  await login("viewer", "canteen-viewer-demo");
                  addToast("Signed in as Demo Viewer");
                  onClose();
                }}
                className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-semibold"
              >
                One-Tap Demo Viewer
              </button>
            </div>
          </div>
        )}

        {tab === "otp" && (
          <div className="space-y-3 text-xs">
            {showSetPwdAfterOtp ? (
              <form onSubmit={handleSetPasswordAfterOtp} className="space-y-3">
                <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 flex items-center gap-2 text-emerald-800 dark:text-emerald-200">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>Email verified! Optionally create a password for future sign-ins.</span>
                </div>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={newPasswordAfterOtp}
                  onChange={(e) => setNewPasswordAfterOtp(e.target.value)}
                  placeholder="Create password (min 8 chars)"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
                <div className="flex gap-2">
                  <button type="button" onClick={onClose} className="px-4 py-2 rounded-lg border">Skip</button>
                  <button type="submit" className="flex-1 py-2 rounded-lg bg-[#16A34A] text-white font-semibold">Save Password</button>
                </div>
              </form>
            ) : !otpSent ? (
              <form onSubmit={handleRequestOtp} className="space-y-3">
                <label className="block font-medium">Email Address</label>
                <input
                  type="email"
                  required
                  value={otpEmail}
                  onChange={(e) => setOtpEmail(e.target.value)}
                  placeholder="manager@campus.edu"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
                <button type="submit" className="w-full py-2.5 rounded-xl bg-[#16A34A] text-white font-semibold">
                  Send 6-Digit OTP
                </button>
              </form>
            ) : (
              <form onSubmit={handleVerifyOtp} className="space-y-3">
                {devOtpPreview && (
                  <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-900 dark:text-amber-200">
                    Local Dev OTP Preview (SMTP unset): <strong className="font-mono text-sm">{devOtpPreview}</strong>
                  </div>
                )}
                <label className="block font-medium">Enter 6-Digit OTP sent to {otpEmail}</label>
                <input
                  type="text"
                  required
                  maxLength={6}
                  pattern="[0-9]{6}"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="123456"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent font-mono tracking-widest text-center text-base"
                />
                <div className="flex gap-2">
                  <button type="button" onClick={() => setOtpSent(false)} className="px-3 py-2 rounded-lg border">Back</button>
                  <button type="submit" className="flex-1 py-2 rounded-lg bg-[#16A34A] text-white font-semibold">
                    Verify OTP & Sign In
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        {tab === "register" && (
          <form onSubmit={handleRegister} className="space-y-3 text-xs">
            <input
              type="text"
              required
              minLength={2}
              value={regName}
              onChange={(e) => setRegName(e.target.value)}
              placeholder="Full Name"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
            />
            <input
              type="email"
              required
              value={regEmail}
              onChange={(e) => setRegEmail(e.target.value)}
              placeholder="Email Address"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
            />
            <input
              type="password"
              required
              minLength={8}
              value={regPassword}
              onChange={(e) => setRegPassword(e.target.value)}
              placeholder="Create Password (min 8 characters)"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
            />
            <input
              type="password"
              required
              minLength={8}
              value={regConfirm}
              onChange={(e) => setRegConfirm(e.target.value)}
              placeholder="Confirm Password"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
            />
            <select
              value={regRole}
              onChange={(e) => setRegRole(e.target.value as "manager" | "viewer")}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
            >
              <option value="manager">Manager Role (Full Access)</option>
              <option value="viewer">Viewer Role (Read-Only)</option>
            </select>
            <button type="submit" className="w-full py-2.5 rounded-xl bg-[#16A34A] text-white font-semibold">
              Create Account & Sign In
            </button>
          </form>
        )}
      </Card>
    </div>
  );
};
