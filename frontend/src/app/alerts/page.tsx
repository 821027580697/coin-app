"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { alertApi } from "@/lib/api";
import { useAlertStore } from "@/lib/store";
import { useUserNotifications } from "@/hooks/useWebSocket";
import { LoadingSpinner, EmptyState } from "@/components/LoadingSpinner";
import { RealtimeIndicator } from "@/components/RealtimeIndicator";
import toast from "react-hot-toast";
import {
  Bell, BellOff, CheckCheck, Trash2, Plus,
  TrendingUp, TrendingDown, AlertTriangle, Bot, Info,
} from "lucide-react";
import type { Alert } from "@/types";

const ALERT_ICONS: Record<string, any> = {
  price_above: TrendingUp,
  price_below: TrendingDown,
  trade_executed: Bot,
  strategy_status: Bot,
  risk_warning: AlertTriangle,
  ai_signal: Bot,
  system: Info,
};

function CreateAlertModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    alert_type: "price_above",
    channel: "web",
    title: "",
    message: "",
    market: "KRW-BTC",
    target_price: 0,
  });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.target_price <= 0) {
      toast.error("목표 가격을 입력하세요");
      return;
    }
    setSubmitting(true);
    try {
      const payload = {
        ...form,
        title: form.title || `${form.market} ${form.alert_type === "price_above" ? "상승" : "하락"} ${form.target_price.toLocaleString()}원`,
      };
      await alertApi.create(payload);
      toast.success("알림이 생성되었습니다");
      onCreated();
      onClose();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "알림 생성 실패");
    } finally {
      setSubmitting(false);
    }
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={onClose}>
      <div className="card w-full max-w-md" onClick={(e) => e.stopPropagation()}>
        <h3 className="text-lg font-semibold mb-4">가격 알림 생성</h3>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">유형</label>
            <select className="input-field" value={form.alert_type} onChange={(e) => setForm({ ...form, alert_type: e.target.value })}>
              <option value="price_above">가격 상승 도달</option>
              <option value="price_below">가격 하락 도달</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">마켓</label>
            <input className="input-field" value={form.market} onChange={(e) => setForm({ ...form, market: e.target.value })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">목표 가격 (원)</label>
            <input type="number" className="input-field" value={form.target_price} onChange={(e) => setForm({ ...form, target_price: Number(e.target.value) })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">알림 채널</label>
            <select className="input-field" value={form.channel} onChange={(e) => setForm({ ...form, channel: e.target.value })}>
              <option value="web">웹</option>
              <option value="telegram">텔레그램</option>
              <option value="kakao">카카오톡</option>
              <option value="all">전체</option>
            </select>
          </div>
          <div className="flex gap-3 justify-end">
            <button type="button" onClick={onClose} className="btn-secondary">취소</button>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? "생성 중..." : "생성"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function AlertsContent() {
  const { alerts, setAlerts, unreadCount } = useAlertStore();
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(true);

  // Auto-refresh on new notification events
  const { events, isConnected } = useUserNotifications();
  useEffect(() => {
    const latest = events[0];
    if (latest && latest.type !== "heartbeat") {
      load();
    }
  }, [events]);

  const load = () => {
    alertApi.list({ limit: 100 })
      .then((r) => setAlerts(r.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, []);

  const handleReadAll = async () => {
    await alertApi.readAll();
    load();
    toast.success("모두 읽음 처리됨");
  };

  const handleDelete = async (id: number) => {
    await alertApi.delete(id);
    load();
  };

  if (loading) return <LoadingSpinner size="lg" />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h2 className="text-2xl font-bold">알림</h2>
          {unreadCount > 0 && (
            <span className="bg-red-500 text-white text-xs px-2 py-0.5 rounded-full">{unreadCount}</span>
          )}
          <RealtimeIndicator connected={isConnected} />
        </div>
        <div className="flex gap-2">
          {unreadCount > 0 && (
            <button onClick={handleReadAll} className="btn-secondary flex items-center gap-2">
              <CheckCheck size={16} /> 모두 읽음
            </button>
          )}
          <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2">
            <Plus size={16} /> 새 알림
          </button>
        </div>
      </div>

      <CreateAlertModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={load} />

      {alerts.length === 0 ? (
        <div className="card text-center py-12">
          <EmptyState
            icon={<BellOff size={48} />}
            title="알림이 없습니다"
            description="가격 알림을 생성하여 시장 변동을 추적하세요"
          />
        </div>
      ) : (
        <div className="space-y-2">
          {alerts.map((a: Alert) => {
            const Icon = ALERT_ICONS[a.alert_type] || Bell;
            return (
              <div
                key={a.id}
                className={`card flex items-start gap-4 transition-colors ${!a.is_read ? "border-primary-500/30" : ""}`}
              >
                <div className={`p-2 rounded-lg ${!a.is_read ? "bg-primary-500/20" : "bg-gray-800"}`}>
                  <Icon size={18} className={!a.is_read ? "text-primary-400" : "text-gray-500"} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h4 className="font-medium">{a.title}</h4>
                    {!a.is_read && <span className="w-2 h-2 rounded-full bg-primary-400" />}
                  </div>
                  <p className="text-sm text-gray-400 mt-0.5">{a.message}</p>
                  <p className="text-xs text-gray-600 mt-1">
                    {new Date(a.created_at).toLocaleString("ko-KR")}
                    {a.market && ` | ${a.market}`}
                    {a.target_price && ` | ${a.target_price.toLocaleString()}원`}
                  </p>
                </div>
                <button onClick={() => handleDelete(a.id)} className="text-gray-600 hover:text-red-400 transition-colors">
                  <Trash2 size={16} />
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function AlertsPage() {
  return (
    <AuthGuard>
      <AlertsContent />
    </AuthGuard>
  );
}
