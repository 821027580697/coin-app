"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { authApi } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import toast from "react-hot-toast";
import { Shield, Key, Bell, Globe, Plus, Trash2 } from "lucide-react";
import type { ApiKey } from "@/types";

function SettingsContent() {
  const { user, setUser } = useAuthStore();
  const [apiKeys, setApiKeys] = useState<ApiKey[]>([]);
  const [newKey, setNewKey] = useState({ access_key: "", secret_key: "", label: "" });
  const [totpCode, setTotpCode] = useState("");
  const [setup2FA, setSetup2FA] = useState<{ secret: string; qr_code_url: string } | null>(null);
  const [profile, setProfile] = useState({ telegram_chat_id: "", allowed_ips: "" });

  useEffect(() => {
    authApi.listApiKeys().then((r) => setApiKeys(r.data)).catch(() => {});
    if (user) {
      setProfile({
        telegram_chat_id: user.telegram_chat_id || "",
        allowed_ips: "",
      });
    }
  }, [user]);

  const handleAddKey = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await authApi.createApiKey(newKey);
      toast.success("API 키가 등록되었습니다");
      setNewKey({ access_key: "", secret_key: "", label: "" });
      const res = await authApi.listApiKeys();
      setApiKeys(res.data);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "등록 실패");
    }
  };

  const handleDeleteKey = async (id: number) => {
    if (!confirm("API 키를 삭제하시겠습니까?")) return;
    await authApi.deleteApiKey(id);
    const res = await authApi.listApiKeys();
    setApiKeys(res.data);
    toast.success("삭제됨");
  };

  const handleSetup2FA = async () => {
    try {
      const res = await authApi.setup2FA();
      setSetup2FA(res.data);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "2FA 설정 실패");
    }
  };

  const handleEnable2FA = async () => {
    try {
      await authApi.enable2FA(totpCode);
      toast.success("2FA 활성화됨");
      const me = await authApi.getMe();
      setUser(me.data);
      setSetup2FA(null);
      setTotpCode("");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "활성화 실패");
    }
  };

  const handleDisable2FA = async () => {
    try {
      await authApi.disable2FA(totpCode);
      toast.success("2FA 비활성화됨");
      const me = await authApi.getMe();
      setUser(me.data);
      setTotpCode("");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "비활성화 실패");
    }
  };

  const handleUpdateProfile = async () => {
    try {
      const res = await authApi.updateMe(profile);
      setUser(res.data);
      toast.success("프로필 업데이트됨");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "업데이트 실패");
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <h2 className="text-2xl font-bold">설정</h2>

      {/* API Keys */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Key size={18} className="text-primary-400" />
          <h3 className="text-lg font-semibold">업비트 API 키</h3>
        </div>

        {apiKeys.length > 0 && (
          <div className="space-y-2 mb-4">
            {apiKeys.map((k) => (
              <div key={k.id} className="flex items-center justify-between bg-gray-800 rounded-lg p-3">
                <div>
                  <p className="font-medium">{k.label || `Key #${k.id}`}</p>
                  <p className="text-xs text-gray-500">{k.exchange} | {new Date(k.created_at).toLocaleDateString("ko-KR")}</p>
                </div>
                <button onClick={() => handleDeleteKey(k.id)} className="text-gray-500 hover:text-red-400">
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleAddKey} className="space-y-3">
          <input
            className="input-field"
            placeholder="라벨 (선택)"
            value={newKey.label}
            onChange={(e) => setNewKey({ ...newKey, label: e.target.value })}
          />
          <input
            className="input-field"
            placeholder="Access Key"
            value={newKey.access_key}
            onChange={(e) => setNewKey({ ...newKey, access_key: e.target.value })}
            required
          />
          <input
            className="input-field"
            type="password"
            placeholder="Secret Key"
            value={newKey.secret_key}
            onChange={(e) => setNewKey({ ...newKey, secret_key: e.target.value })}
            required
          />
          <button type="submit" className="btn-primary flex items-center gap-2">
            <Plus size={16} /> API 키 등록
          </button>
        </form>
      </div>

      {/* 2FA */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Shield size={18} className="text-primary-400" />
          <h3 className="text-lg font-semibold">2단계 인증 (2FA)</h3>
        </div>

        <p className="text-sm text-gray-400 mb-4">
          상태: {user?.is_2fa_enabled ? (
            <span className="text-green-400">활성화</span>
          ) : (
            <span className="text-yellow-400">비활성화</span>
          )}
        </p>

        {!user?.is_2fa_enabled && !setup2FA && (
          <button onClick={handleSetup2FA} className="btn-primary">2FA 설정</button>
        )}

        {setup2FA && (
          <div className="space-y-3">
            <p className="text-sm text-gray-400">
              Google Authenticator 등에서 아래 URI를 사용하여 등록하세요:
            </p>
            <code className="block bg-gray-800 p-3 rounded text-xs break-all">{setup2FA.qr_code_url}</code>
            <p className="text-xs text-gray-500">시크릿: {setup2FA.secret}</p>
            <div className="flex gap-2">
              <input
                className="input-field flex-1"
                placeholder="6자리 인증 코드"
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
              />
              <button onClick={handleEnable2FA} className="btn-primary">활성화</button>
            </div>
          </div>
        )}

        {user?.is_2fa_enabled && (
          <div className="flex gap-2">
            <input
              className="input-field flex-1"
              placeholder="비활성화를 위한 인증 코드"
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value)}
            />
            <button onClick={handleDisable2FA} className="btn-danger">비활성화</button>
          </div>
        )}
      </div>

      {/* Notifications */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Bell size={18} className="text-primary-400" />
          <h3 className="text-lg font-semibold">알림 설정</h3>
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-sm text-gray-400 mb-1">텔레그램 Chat ID</label>
            <input
              className="input-field"
              placeholder="123456789"
              value={profile.telegram_chat_id}
              onChange={(e) => setProfile({ ...profile, telegram_chat_id: e.target.value })}
            />
          </div>
        </div>
      </div>

      {/* IP Whitelist */}
      <div className="card">
        <div className="flex items-center gap-2 mb-4">
          <Globe size={18} className="text-primary-400" />
          <h3 className="text-lg font-semibold">IP 허용 목록</h3>
        </div>
        <div>
          <label className="block text-sm text-gray-400 mb-1">허용 IP (JSON 배열, 비워두면 모든 IP 허용)</label>
          <input
            className="input-field"
            placeholder='["1.2.3.4", "5.6.7.8"]'
            value={profile.allowed_ips}
            onChange={(e) => setProfile({ ...profile, allowed_ips: e.target.value })}
          />
        </div>
        <button onClick={handleUpdateProfile} className="btn-primary mt-4">저장</button>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <AuthGuard>
      <SettingsContent />
    </AuthGuard>
  );
}
