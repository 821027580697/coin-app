"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { portfolioApi, strategyApi, marketApi, alertApi } from "@/lib/api";
import { useStrategyStore, usePortfolioStore, useAlertStore } from "@/lib/store";
import {
  TrendingUp, TrendingDown, Activity, Wallet,
  Bot, Bell, ArrowUpRight, ArrowDownRight,
} from "lucide-react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, AreaChart, Area,
} from "recharts";
import type { Strategy, Ticker } from "@/types";

function StatCard({
  label,
  value,
  change,
  icon: Icon,
}: {
  label: string;
  value: string;
  change?: number;
  icon: any;
}) {
  return (
    <div className="card">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm text-gray-400">{label}</span>
        <Icon size={18} className="text-gray-500" />
      </div>
      <p className="text-2xl font-bold">{value}</p>
      {change !== undefined && (
        <div className={`flex items-center gap-1 mt-1 text-sm ${change >= 0 ? "text-up" : "text-down"}`}>
          {change >= 0 ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
          {change >= 0 ? "+" : ""}{change.toFixed(2)}%
        </div>
      )}
    </div>
  );
}

function DashboardContent() {
  const { summary, setSummary } = usePortfolioStore();
  const { strategies, setStrategies } = useStrategyStore();
  const { setAlerts, unreadCount } = useAlertStore();
  const [tickers, setTickers] = useState<Ticker[]>([]);
  const [snapshots, setSnapshots] = useState<any[]>([]);

  useEffect(() => {
    portfolioApi.summary().then((r) => setSummary(r.data)).catch(() => {});
    strategyApi.list().then((r) => setStrategies(r.data)).catch(() => {});
    alertApi.list({ limit: 20 }).then((r) => setAlerts(r.data)).catch(() => {});
    portfolioApi.snapshots(30).then((r) => setSnapshots(r.data.reverse())).catch(() => {});
    marketApi
      .tickers("KRW-BTC,KRW-ETH,KRW-XRP,KRW-SOL,KRW-DOGE")
      .then((r) => setTickers(r.data))
      .catch(() => {});
  }, [setSummary, setStrategies, setAlerts]);

  const runningStrategies = strategies.filter((s: Strategy) => s.status === "running").length;
  const totalProfit = strategies.reduce((sum: number, s: Strategy) => sum + s.total_profit, 0);

  const formatKRW = (n: number) =>
    new Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW", maximumFractionDigits: 0 }).format(n);

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">대시보드</h2>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="총 자산"
          value={formatKRW(summary?.total_asset_value || 0)}
          change={summary?.daily_profit_loss_pct}
          icon={Wallet}
        />
        <StatCard
          label="일일 손익"
          value={formatKRW(summary?.daily_profit_loss || 0)}
          change={summary?.daily_profit_loss_pct}
          icon={summary?.daily_profit_loss ?? 0 >= 0 ? TrendingUp : TrendingDown}
        />
        <StatCard
          label="활성 전략"
          value={`${runningStrategies} / ${strategies.length}`}
          icon={Bot}
        />
        <StatCard
          label="미읽은 알림"
          value={`${unreadCount}건`}
          icon={Bell}
        />
      </div>

      {/* Charts + Tickers */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Portfolio chart */}
        <div className="card lg:col-span-2">
          <h3 className="text-lg font-semibold mb-4">자산 추이</h3>
          <ResponsiveContainer width="100%" height={300}>
            <AreaChart data={snapshots}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis
                dataKey="snapshot_at"
                tickFormatter={(v) => new Date(v).toLocaleDateString("ko-KR", { month: "short", day: "numeric" })}
                stroke="#6b7280"
                fontSize={12}
              />
              <YAxis stroke="#6b7280" fontSize={12} tickFormatter={(v) => `${(v / 1000000).toFixed(1)}M`} />
              <Tooltip
                contentStyle={{ backgroundColor: "#1f2937", border: "1px solid #374151", borderRadius: "8px" }}
                labelStyle={{ color: "#9ca3af" }}
                formatter={(value: number) => [formatKRW(value), "자산"]}
              />
              <Area type="monotone" dataKey="total_asset_value" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.1} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Market tickers */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">시세</h3>
          <div className="space-y-3">
            {tickers.map((t: any) => (
              <div key={t.market} className="flex items-center justify-between py-2 border-b border-gray-800 last:border-0">
                <div>
                  <p className="font-medium">{t.market.replace("KRW-", "")}</p>
                  <p className="text-xs text-gray-500">{t.market}</p>
                </div>
                <div className="text-right">
                  <p className="font-medium">{t.trade_price?.toLocaleString()}원</p>
                  <p className={`text-xs ${t.signed_change_rate >= 0 ? "text-up" : "text-down"}`}>
                    {t.signed_change_rate >= 0 ? "+" : ""}
                    {(t.signed_change_rate * 100).toFixed(2)}%
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Active strategies */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">활성 전략</h3>
        {strategies.filter((s: Strategy) => s.status === "running").length === 0 ? (
          <p className="text-gray-500 text-sm">실행 중인 전략이 없습니다.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-400 border-b border-gray-800">
                  <th className="text-left pb-2">전략명</th>
                  <th className="text-left pb-2">유형</th>
                  <th className="text-left pb-2">마켓</th>
                  <th className="text-right pb-2">수익</th>
                  <th className="text-right pb-2">거래수</th>
                  <th className="text-right pb-2">승률</th>
                </tr>
              </thead>
              <tbody>
                {strategies
                  .filter((s: Strategy) => s.status === "running")
                  .map((s: Strategy) => (
                    <tr key={s.id} className="border-b border-gray-800/50">
                      <td className="py-2 font-medium">{s.name}</td>
                      <td className="py-2 text-gray-400">{s.strategy_type.toUpperCase()}</td>
                      <td className="py-2 text-gray-400">{s.market}</td>
                      <td className={`py-2 text-right ${s.total_profit >= 0 ? "text-up" : "text-down"}`}>
                        {formatKRW(s.total_profit)}
                      </td>
                      <td className="py-2 text-right text-gray-400">{s.total_trades}</td>
                      <td className="py-2 text-right text-gray-400">{s.win_rate.toFixed(1)}%</td>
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

export default function DashboardPage() {
  return (
    <AuthGuard>
      <DashboardContent />
    </AuthGuard>
  );
}
