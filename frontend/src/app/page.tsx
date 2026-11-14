"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { APP_NAME, SUPPORT_HREF, SUPPORT_LABEL } from "@/lib/app-config";
import { Bot } from "lucide-react";
import LangToggle from "@/components/LangToggle";
import { useT } from "@/lib/i18n";

export default function LoginPage() {
  const [employeeCode, setEmployeeCode] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const { setUser } = useAuth();
  const router = useRouter();
  const t = useT();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!employeeCode.trim() || !password) return;

    setLoading(true);
    setError("");

    try {
      const data = await login(employeeCode.trim(), password);
      setUser(data);
      router.push("/chat");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : t("Login failed", "Đăng nhập thất bại"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-surface text-on-surface overflow-x-hidden p-6 font-inter">
      {/* Top Branding */}
      <header className="absolute top-0 left-0 w-full flex items-center justify-between px-6 py-6 z-50">
        <div className="flex items-center gap-2 font-bold tracking-tight">
          <Bot size={28} strokeWidth={1.5} className="text-primary" />
          <span className="text-xl text-primary">{APP_NAME}</span>
        </div>
        <LangToggle />
      </header>

      {/* Main Content */}
      <main className="flex-grow flex flex-col items-center justify-center w-full max-w-[400px] animate-fade-in mt-12 pb-20">

        <div className="text-center space-y-3 mb-10">
          <h1 className="text-[2.5rem] font-bold tracking-tight text-on-surface">{t("Welcome back", "Chào mừng trở lại")}</h1>
          <p className="text-on-surface-variant text-base">{t("Enter your Employee ID and password to continue", "Nhập mã nhân viên và mật khẩu để tiếp tục")}</p>
        </div>

        <form onSubmit={handleLogin} className="w-full space-y-5">
          <div className="relative">
            <input
              id="employee_id"
              type="text"
              value={employeeCode}
              onChange={(e) => setEmployeeCode(e.target.value)}
              placeholder={t("Employee ID", "Mã nhân viên")}
              aria-label={t("Employee ID", "Mã nhân viên")}
              autoComplete="username"
              className="w-full bg-surface border border-outline px-5 py-4 rounded-xl text-on-surface text-base outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-on-surface-variant/60"
              autoFocus
            />
          </div>
          <div className="relative">
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t("Password", "Mật khẩu")}
              aria-label={t("Password", "Mật khẩu")}
              autoComplete="current-password"
              className="w-full bg-surface border border-outline px-5 py-4 rounded-xl text-on-surface text-base outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-on-surface-variant/60"
            />
          </div>

          {error && (
            <div className="text-error text-sm font-medium text-center bg-error/10 py-2.5 rounded-lg border border-error/20">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !employeeCode.trim() || !password}
            className="w-full bg-primary text-on-primary py-4 rounded-full font-semibold text-base hover:bg-primary-container transition-all active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed mt-2"
          >
            {loading ? t("Continuing...", "Đang tiếp tục...") : t("Continue", "Tiếp tục")}
          </button>

          <div className="text-center mt-6">
            <p className="text-sm font-medium text-on-surface-variant">
              {SUPPORT_HREF ? (
                <>
                  {t("Need help?", "Cần hỗ trợ?")}{" "}
                  <a href={SUPPORT_HREF} className="underline hover:text-primary">
                    {t("Contact", "Liên hệ")} {SUPPORT_LABEL}
                  </a>
                </>
              ) : (
                <>{t("Need help? Contact", "Cần hỗ trợ? Liên hệ")} {SUPPORT_LABEL}.</>
              )}
            </p>
          </div>
        </form>

      </main>
    </div>
  );
}
