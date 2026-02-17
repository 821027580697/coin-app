"use client";

import { useEffect, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { portfolioApi, strategyApi, marketApi, alertApi } from "@/lib/api";
import { useStrategyStore, usePortfolioStore, useAlertStore } from "@/lib/store";
import { useTickerStream, useUserNotifications } from "@/hooks/useWebSocket";
import { RealtimeIndicator } from "@/components/RealtimeIndicator";
import { LoadingSpinner, ErrorState, EmptyState } from "@/components/LoadingSpinner";
import {
  TrendingUp, TrendingDown, Activity, Wallet,
  Bot, Bell, ArrowUpRight, ArrowDownRight, RefreshCw,
} from "lucide-react";
import {
  XAxis, YAxis, CartesianGrid,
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

function LiveTickerRow({ market }: { market: string }) {
  const { ticker, isConnected } = useTickerStream(market);

  if (!ticker) return null;

  return (
    <div className="flex items-center justify-between py-2 border-b border-gray-800 last:border-0">
      <div className="flex items-center gap-2">
        <div>
          <p className="font-medium">{market.replace("KRW-", "")}</p>
          <p className="text-xs text-gray-500">{market}</p>
        </div>
        {isConnected && (
          <span className="relative flex h-1.5 w-1.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-green-500" />
          </span>
        )}
      </div>
      <div className="text-right">
        <p className="font-medium">{ticker.trade_price?.toLocaleString()}원</p>
        <p className={`text-xs ${(ticker.signed_change_rate ?? 0) >= 0 ? "text-up" : "text-down"}`}>
          {(ticker.signed_change_rate ?? 0) >= 0 ? "+" : ""}
          {((ticker.signed_change_rate ?? 0) * 100).toFixed(2)}%
        </p>
      </div>
    </div>
  );
}

function NotificationBanner() {
  const { events, isConnected } = useUserNotifications();
  const latestEvent = events[0];

  if (!latestEvent || latestEvent.type === "heartbeat") return null;

  return (
    <div className="bg-primary-500/10 border border-primary-500/30 rounded-lg p-3 flex items-center gap-3">
      <Activity size={16} className="text-primary-400 shrink-0" />
      <div className="flex-1 min-w-0">
        <p className="text-sm text-primary-300 truncate">
          {latestEvent.data?.strategy_name && `[${latestEvent.data.strategy_name}] `}
          {latestEvent.data?.reason || latestEvent.message || "새 이벤트"}
        </p>
      </div>
      <RealtimeIndicator connected={isConnected} />
    </div>
  );
}

function DashboardContent() {
  const { summary, setSummary } = usePortfolioStore();
  const { strategies, setStrategies } = useStrategyStore();
  const { setAlerts, unreadCount } = useAlertStore();
  const [tickers, setTickers] = useState<Ticker[]>([]);
  const [snapshots, setSnapshots] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  const loadData = () => {
    setLoading(true);
    setError(false);
    Promise.all([
      portfolioApi.summary().then((r) => setSummary(r.data)),
      strategyApi.list().then((r) => setStrategies(r.data)),
      alertApi.list({ limit: 20 }).then((r) => setAlerts(r.data)),
      portfolioApi.snapshots(30).then((r) => setSnapshots(r.data.reverse())),
      marketApi
        .tickers("KRW-BTC,KRW-ETH,KRW-XRP,KRW-SOL,KRW-DOGE")
        .then((r) => setTickers(r.data)),
    ])
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  };

  useEffect(() => { loadData(); }, []);

  if (loading) return <LoadingSpinner size="lg" />;
  if (error) return <ErrorState message="대시보드 데이터를 불러올 수 없습니다" onRetry={loadData} />;

  const runningStrategies = strategies.filter((s: Strategy) => s.status === "running").length;

  const formatKRW = (n: number) =>
    new Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW", maximumFractionDigits: 0 }).format(n);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">대시보드</h2>
        <div className="flex items-center gap-3">
          <RealtimeIndicator connected={true} />
          <button onClick={loadData} className="btn-secondary p-2" title="새로고침">
            <RefreshCw size={16} />
          </button>
        </div>
      </div>

      {/* Live notification banner */}
      <NotificationBanner />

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
          icon={(summary?.daily_profit_loss ?? 0) >= 0 ? TrendingUp : TrendingDown}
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
          {snapshots.length > 0 ? (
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
          ) : (
            <EmptyState title="자산 추이 데이터가 없습니다" description="전략 실행 후 데이터가 축적됩니다" />
          )}
        </div>

        {/* Live market tickers via WebSocket */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold">실시간 시세</h3>
          </div>
          <div className="space-y-1">
            {["KRW-BTC", "KRW-ETH", "KRW-XRP", "KRW-SOL", "KRW-DOGE"].map((market) => (
              <LiveTickerRow key={market} market={market} />
            ))}
          </div>
          {tickers.length > 0 && (
            <div className="mt-3 pt-3 border-t border-gray-800">
              <p className="text-xs text-gray-600">
                거래대금 (24h): {formatKRW(tickers.reduce((sum: number, t: any) => sum + (t.acc_trade_price_24h || 0), 0))}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Active strategies */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">활성 전략</h3>
        {strategies.filter((s: Strategy) => s.status === "running").length === 0 ? (
          <EmptyState
            icon={<Bot size={36} />}
            title="실행 중인 전략이 없습니다"
            description="전략 관리 페이지에서 새 전략을 시작하세요"
          />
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
                    <tr key={s.id} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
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
