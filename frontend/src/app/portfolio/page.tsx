"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { portfolioApi, orderApi } from "@/lib/api";
import { usePortfolioStore } from "@/lib/store";
import {
  PieChart, Pie, Cell, ResponsiveContainer, Tooltip,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from "recharts";
import type { Trade } from "@/types";

const COLORS = ["#3b82f6", "#ef4444", "#f59e0b", "#10b981", "#8b5cf6", "#ec4899"];

function PortfolioContent() {
  const { summary, setSummary } = usePortfolioStore();
  const [trades, setTrades] = useState<Trade[]>([]);
  const [snapshots, setSnapshots] = useState<any[]>([]);

  useEffect(() => {
    portfolioApi.summary().then((r) => setSummary(r.data)).catch(() => {});
    portfolioApi.snapshots(30).then((r) => setSnapshots(r.data.reverse())).catch(() => {});
    orderApi.trades({ limit: 20 }).then((r) => setTrades(r.data)).catch(() => {});
  }, [setSummary]);

  const formatKRW = (n: number) =>
    new Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW", maximumFractionDigits: 0 }).format(n);

  let holdings: { name: string; value: number }[] = [];
  try {
    const h = JSON.parse(summary?.holdings || "{}");
    holdings = Object.entries(h).map(([name, value]) => ({ name, value: value as number }));
  } catch {}

  const dailyPnL = snapshots.map((s) => ({
    date: new Date(s.snapshot_at).toLocaleDateString("ko-KR", { month: "short", day: "numeric" }),
    pnl: s.daily_profit_loss,
  }));

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">포트폴리오</h2>

      {/* Summary cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card">
          <p className="text-sm text-gray-400">총 자산</p>
          <p className="text-3xl font-bold mt-1">{formatKRW(summary?.total_asset_value || 0)}</p>
        </div>
        <div className="card">
          <p className="text-sm text-gray-400">누적 손익</p>
          <p className={`text-3xl font-bold mt-1 ${(summary?.cumulative_profit_loss ?? 0) >= 0 ? "text-up" : "text-down"}`}>
            {formatKRW(summary?.cumulative_profit_loss || 0)}
          </p>
          <p className={`text-sm ${(summary?.cumulative_profit_loss_pct ?? 0) >= 0 ? "text-up" : "text-down"}`}>
            {(summary?.cumulative_profit_loss_pct ?? 0) >= 0 ? "+" : ""}
            {(summary?.cumulative_profit_loss_pct || 0).toFixed(2)}%
          </p>
        </div>
        <div className="card">
          <p className="text-sm text-gray-400">보유 KRW</p>
          <p className="text-3xl font-bold mt-1">{formatKRW(summary?.total_krw || 0)}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Holdings pie */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">보유 자산 비중</h3>
          {holdings.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={holdings} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label>
                  {holdings.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: "#1f2937", border: "1px solid #374151", borderRadius: "8px" }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-500 text-center py-12">보유 자산 데이터가 없습니다</p>
          )}
        </div>

        {/* Daily P&L */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">일별 손익</h3>
          {dailyPnL.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={dailyPnL}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="date" stroke="#6b7280" fontSize={12} />
                <YAxis stroke="#6b7280" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#1f2937", border: "1px solid #374151", borderRadius: "8px" }} />
                <Bar dataKey="pnl" fill="#3b82f6" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-gray-500 text-center py-12">손익 데이터가 없습니다</p>
          )}
        </div>
      </div>

      {/* Recent trades */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">최근 거래</h3>
        {trades.length === 0 ? (
          <p className="text-gray-500 text-sm">거래 기록이 없습니다.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2">시간</th>
                  <th className="text-left pb-2">마켓</th>
                  <th className="text-left pb-2">유형</th>
                  <th className="text-right pb-2">가격</th>
                  <th className="text-right pb-2">수량</th>
                  <th className="text-right pb-2">금액</th>
                  <th className="text-right pb-2">손익</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t: Trade) => (
                  <tr key={t.id} className="border-b border-gray-800/50">
                    <td className="py-2 text-gray-400">
                      {new Date(t.executed_at).toLocaleString("ko-KR")}
                    </td>
                    <td className="py-2">{t.market}</td>
                    <td className={`py-2 ${t.side === "buy" ? "text-up" : "text-down"}`}>
                      {t.side === "buy" ? "매수" : "매도"}
                    </td>
                    <td className="py-2 text-right">{t.price.toLocaleString()}</td>
                    <td className="py-2 text-right">{t.volume.toFixed(8)}</td>
                    <td className="py-2 text-right">{formatKRW(t.total_krw)}</td>
                    <td className={`py-2 text-right ${(t.profit_loss ?? 0) >= 0 ? "text-up" : "text-down"}`}>
                      {t.profit_loss != null ? formatKRW(t.profit_loss) : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default function PortfolioPage() {
  return (
    <AuthGuard>
      <PortfolioContent />
    </AuthGuard>
  );
}
