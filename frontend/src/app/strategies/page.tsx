"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { strategyApi } from "@/lib/api";
import { useStrategyStore } from "@/lib/store";
import toast from "react-hot-toast";
import { Plus, Play, Square, Trash2, Settings } from "lucide-react";
import type { Strategy } from "@/types";

const STRATEGY_LABELS: Record<string, string> = {
  grid: "그리드",
  dca: "DCA (적립식)",
  trend: "추세추종",
  scalping: "스캘핑",
  ai: "AI 전략",
};

const STATUS_BADGE: Record<string, string> = {
  running: "badge-running",
  stopped: "badge-stopped",
  idle: "badge-stopped",
  error: "badge-error",
  paused: "badge-stopped",
};

const STATUS_LABELS: Record<string, string> = {
  running: "실행중",
  stopped: "중지",
  idle: "대기",
  error: "오류",
  paused: "일시정지",
};

function CreateStrategyModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: () => void;
}) {
  const [form, setForm] = useState({
    name: "",
    strategy_type: "grid",
    market: "KRW-BTC",
    max_investment: 1000000,
    stop_loss_pct: 5,
    parameters: "{}",
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await strategyApi.create(form);
      toast.success("전략이 생성되었습니다");
      onCreated();
      onClose();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "전략 생성 실패");
    }
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={onClose}>
      <div className="card w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <h3 className="text-lg font-semibold mb-4">새 전략 생성</h3>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">전략명</label>
            <input
              className="input-field"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="BTC 그리드 전략"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">전략 유형</label>
              <select
                className="input-field"
                value={form.strategy_type}
                onChange={(e) => setForm({ ...form, strategy_type: e.target.value })}
              >
                {Object.entries(STRATEGY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">마켓</label>
              <input
                className="input-field"
                value={form.market}
                onChange={(e) => setForm({ ...form, market: e.target.value })}
                placeholder="KRW-BTC"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-gray-400 mb-1">최대 투자금 (원)</label>
              <input
                type="number"
                className="input-field"
                value={form.max_investment}
                onChange={(e) => setForm({ ...form, max_investment: Number(e.target.value) })}
              />
            </div>
            <div>
              <label className="block text-sm text-gray-400 mb-1">손절 (%)</label>
              <input
                type="number"
                className="input-field"
                value={form.stop_loss_pct}
                onChange={(e) => setForm({ ...form, stop_loss_pct: Number(e.target.value) })}
              />
            </div>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">파라미터 (JSON)</label>
            <textarea
              className="input-field h-24 font-mono text-sm"
              value={form.parameters}
              onChange={(e) => setForm({ ...form, parameters: e.target.value })}
              placeholder='{"upper_price": 50000000, "lower_price": 40000000, "grid_count": 10}'
            />
          </div>
          <div className="flex gap-3 justify-end">
            <button type="button" onClick={onClose} className="btn-secondary">취소</button>
            <button type="submit" className="btn-primary">생성</button>
          </div>
        </form>
      </div>
    </div>
  );
}

function StrategiesContent() {
  const { strategies, setStrategies } = useStrategyStore();
  const [showCreate, setShowCreate] = useState(false);

  const loadStrategies = () => {
    strategyApi.list().then((r) => setStrategies(r.data)).catch(() => {});
  };

  useEffect(() => { loadStrategies(); }, []);

  const handleStart = async (id: number) => {
    try {
      await strategyApi.start(id);
      toast.success("전략 시작됨");
      loadStrategies();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "시작 실패");
    }
  };

  const handleStop = async (id: number) => {
    try {
      await strategyApi.stop(id);
      toast.success("전략 중지됨");
      loadStrategies();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "중지 실패");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("정말 삭제하시겠습니까?")) return;
    try {
      await strategyApi.delete(id);
      toast.success("전략 삭제됨");
      loadStrategies();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "삭제 실패");
    }
  };

  const formatKRW = (n: number) => n.toLocaleString() + "원";

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">전략 관리</h2>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2">
          <Plus size={16} /> 새 전략
        </button>
      </div>

      <CreateStrategyModal open={showCreate} onClose={() => setShowCreate(false)} onCreated={loadStrategies} />

      {strategies.length === 0 ? (
        <div className="card text-center py-12">
          <Bot size={48} className="mx-auto text-gray-600 mb-4" />
          <p className="text-gray-400">등록된 전략이 없습니다.</p>
          <p className="text-gray-500 text-sm mt-1">새 전략을 생성하여 자동매매를 시작하세요.</p>
        </div>
      ) : (
        <div className="grid gap-4">
          {strategies.map((s: Strategy) => (
            <div key={s.id} className="card">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold">{s.name}</h3>
                      <span className={STATUS_BADGE[s.status] || "badge-stopped"}>
                        {STATUS_LABELS[s.status] || s.status}
                      </span>
                    </div>
                    <p className="text-sm text-gray-500 mt-1">
                      {STRATEGY_LABELS[s.strategy_type] || s.strategy_type} | {s.market} | 최대 {formatKRW(s.max_investment)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {s.status === "running" ? (
                    <button onClick={() => handleStop(s.id)} className="btn-secondary flex items-center gap-1">
                      <Square size={14} /> 중지
                    </button>
                  ) : (
                    <button onClick={() => handleStart(s.id)} className="btn-primary flex items-center gap-1">
                      <Play size={14} /> 시작
                    </button>
                  )}
                  <button onClick={() => handleDelete(s.id)} className="btn-danger p-2">
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
              <div className="grid grid-cols-3 gap-4 mt-4 pt-4 border-t border-gray-800">
                <div>
                  <p className="text-xs text-gray-500">총 수익</p>
                  <p className={`font-semibold ${s.total_profit >= 0 ? "text-up" : "text-down"}`}>
                    {formatKRW(s.total_profit)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">총 거래</p>
                  <p className="font-semibold">{s.total_trades}회</p>
                </div>
                <div>
                  <p className="text-xs text-gray-500">승률</p>
                  <p className="font-semibold">{s.win_rate.toFixed(1)}%</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function StrategiesPage() {
  return (
    <AuthGuard>
      <StrategiesContent />
    </AuthGuard>
  );
}
