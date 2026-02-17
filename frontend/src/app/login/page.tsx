"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import toast from "react-hot-toast";
import { authApi } from "@/lib/api";
import { useAuthStore } from "@/lib/store";

type LoginForm = { email: string; password: string; totp_code?: string };
type RegisterForm = { email: string; username: string; password: string };

export default function LoginPage() {
  const router = useRouter();
  const { setUser } = useAuthStore();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [needs2FA, setNeeds2FA] = useState(false);

  const loginForm = useForm<LoginForm>();
  const registerForm = useForm<RegisterForm>();

  const handleLogin = async (data: LoginForm) => {
    try {
      const res = await authApi.login(data);
      localStorage.setItem("access_token", res.data.access_token);
      localStorage.setItem("refresh_token", res.data.refresh_token);
      const me = await authApi.getMe();
      setUser(me.data);
      router.push("/dashboard");
    } catch (err: any) {
      const detail = err.response?.data?.detail || "로그인 실패";
      if (detail.includes("2FA")) {
        setNeeds2FA(true);
      }
      toast.error(detail);
    }
  };

  const handleRegister = async (data: RegisterForm) => {
    try {
      await authApi.register(data);
      toast.success("회원가입 완료! 로그인해주세요.");
      setMode("login");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "회원가입 실패");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4">
      <div className="card w-full max-w-md">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-primary-400">CoinBot</h1>
          <p className="text-gray-500 mt-2">암호화폐 자동매매 플랫폼</p>
        </div>

        {mode === "login" ? (
          <form onSubmit={loginForm.handleSubmit(handleLogin)} className="space-y-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">이메일</label>
              <input
                type="email"
                className="input-field"
                placeholder="email@example.com"
                {...loginForm.register("email", { required: true })}
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">비밀번호</label>
              <input
                type="password"
                className="input-field"
                placeholder="••••••••"
                {...loginForm.register("password", { required: true })}
              />
            </div>
            {needs2FA && (
              <div>
                <label className="block text-sm text-gray-400 mb-1">2FA 코드</label>
                <input
                  type="text"
                  className="input-field"
                  placeholder="6자리 코드"
                  {...loginForm.register("totp_code")}
                />
              </div>
            )}
            <button type="submit" className="btn-primary w-full">
              로그인
            </button>
            <p className="text-center text-sm text-gray-500">
              계정이 없으신가요?{" "}
              <button
                type="button"
                onClick={() => setMode("register")}
                className="text-primary-400 hover:underline"
              >
                회원가입
              </button>
            </p>
          </form>
        ) : (
          <form onSubmit={registerForm.handleSubmit(handleRegister)} className="space-y-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">이메일</label>
              <input
                type="email"
                className="input-field"
                placeholder="email@example.com"
                {...registerForm.register("email", { required: true })}
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">사용자명</label>
              <input
                type="text"
                className="input-field"
                placeholder="username"
                {...registerForm.register("username", { required: true })}
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">비밀번호</label>
              <input
                type="password"
                className="input-field"
                placeholder="••••••••"
                {...registerForm.register("password", { required: true })}
              />
            </div>
            <button type="submit" className="btn-primary w-full">
              회원가입
            </button>
            <p className="text-center text-sm text-gray-500">
              이미 계정이 있으신가요?{" "}
              <button
                type="button"
                onClick={() => setMode("login")}
                className="text-primary-400 hover:underline"
              >
                로그인
              </button>
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
