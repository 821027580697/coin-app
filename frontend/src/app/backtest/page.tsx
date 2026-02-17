"use client";

import { useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { marketApi } from "@/lib/api";
import toast from "react-hot-toast";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import { FlaskConical, Play } from "lucide-react";

interface BacktestResult {
  totalReturn: number;
  totalReturnPct: number;
  trades: number;
  wins: number;
  losses: number;
  winRate: number;
  maxDrawdown: number;
  sharpeRatio: number;
  equityCurve: { date: string; equity: number }[];
  tradeLog: { date: string; action: string; price: number; reason: string }[];
}

function runBacktest(
  candles: any[],
  strategyType: string,
  params: Record<string, number>,
  initialCapital: number,
): BacktestResult {
  const equityCurve: { date: string; equity: number }[] = [];
  const tradeLog: { date: string; action: string; price: number; reason: string }[] = [];
  let capital = initialCapital;
  let holdings = 0;
  let wins = 0;
  let losses = 0;
  let entryPrice = 0;
  let peak = initialCapital;
  let maxDrawdown = 0;

  const closes = candles.map((c) => c.trade_price);

  const sma = (data: number[], period: number, idx: number) => {
    if (idx < period - 1) return null;
    let sum = 0;
    for (let i = idx - period + 1; i <= idx; i++) sum += data[i];
    return sum / period;
  };

  const rsi = (data: number[], period: number, idx: number) => {
    if (idx < period) return 50;
    let gains = 0, lossSum = 0;
    for (let i = idx - period + 1; i <= idx; i++) {
      const diff = data[i] - data[i - 1];
      if (diff > 0) gains += diff;
      else lossSum += -diff;
    }
    const avgGain = gains / period;
    const avgLoss = lossSum / period;
    if (avgLoss === 0) return 100;
    const rs = avgGain / avgLoss;
    return 100 - (100 / (1 + rs));
  };

  for (let i = 30; i < candles.length; i++) {
    const price = closes[i];
    const date = candles[i].candle_date_time_kst?.split("T")[0] || `${i}`;

    let signal = "hold";
    let reason = "";

    if (strategyType === "trend") {
      const shortMA = sma(closes, params.short_ma || 7, i);
      const longMA = sma(closes, params.long_ma || 25, i);
      const prevShort = sma(closes, params.short_ma || 7, i - 1);
      const prevLong = sma(closes, params.long_ma || 25, i - 1);
      const r = rsi(closes, 14, i);

      if (shortMA && longMA && prevShort && prevLong) {
        if (prevShort <= prevLong && shortMA > longMA && r < 70) {
          signal = "buy";
          reason = `골든크로스 (RSI: ${r.toFixed(1)})`;
        } else if (prevShort >= prevLong && shortMA < longMA && r > 30) {
          signal = "sell";
          reason = `데드크로스 (RSI: ${r.toFixed(1)})`;
        }
      }
    } else if (strategyType === "rsi") {
      const r = rsi(closes, params.rsi_period || 14, i);
      if (r < (params.oversold || 30)) {
        signal = "buy";
        reason = `RSI 과매도 (${r.toFixed(1)})`;
      } else if (r > (params.overbought || 70)) {
        signal = "sell";
        reason = `RSI 과매수 (${r.toFixed(1)})`;
      }
    } else if (strategyType === "dca") {
      if (i % (params.interval || 24) === 0 && holdings === 0) {
        signal = "buy";
        reason = "정기 매수";
      }
    }

    if (signal === "buy" && holdings === 0) {
      const amount = capital * 0.95;
      holdings = amount / price;
      capital -= amount;
      entryPrice = price;
      tradeLog.push({ date, action: "매수", price, reason });
    } else if (signal === "sell" && holdings > 0) {
      const sellValue = holdings * price;
      const pnl = sellValue - entryPrice * holdings;
      capital += sellValue;
      if (pnl > 0) wins++;
      else losses++;
      tradeLog.push({ date, action: "매도", price, reason: `${reason} | 손익: ${pnl.toFixed(0)}원` });
      holdings = 0;
    }

    const equity = capital + holdings * price;
    equityCurve.push({ date, equity });
    if (equity > peak) peak = equity;
    const dd = ((peak - equity) / peak) * 100;
    if (dd > maxDrawdown) maxDrawdown = dd;
  }

  const finalEquity = capital + holdings * closes[closes.length - 1];
  const totalReturn = finalEquity - initialCapital;
  const totalReturnPct = (totalReturn / initialCapital) * 100;
  const totalTrades = wins + losses;

  // Simple Sharpe approximation
  const returns = equityCurve.map((e, i) =>
    i > 0 ? (e.equity - equityCurve[i - 1].equity) / equityCurve[i - 1].equity : 0
  ).slice(1);
  const avgReturn = returns.reduce((a, b) => a + b, 0) / returns.length;
  const stdReturn = Math.sqrt(returns.reduce((a, b) => a + (b - avgReturn) ** 2, 0) / returns.length);
  const sharpeRatio = stdReturn > 0 ? (avgReturn / stdReturn) * Math.sqrt(365) : 0;

  return {
    totalReturn,
    totalReturnPct,
    trades: totalTrades,
    wins,
    losses,
    winRate: totalTrades > 0 ? (wins / totalTrades) * 100 : 0,
    maxDrawdown,
    sharpeRatio,
    equityCurve,
    tradeLog: tradeLog.slice(-50),
  };
}

function BacktestContent() {
  const [config, setConfig] = useState({
    market: "KRW-BTC",
    strategy: "trend",
    interval: "days",
    count: 200,
    initial_capital: 10000000,
    short_ma: 7,
    long_ma: 25,
    rsi_period: 14,
    oversold: 30,
    overbought: 70,
  });

  const [result, setResult] = useState<BacktestResult | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRun = async () => {
    setLoading(true);
    try {
      const res = await marketApi.candles(config.market, config.interval, config.count);
      const candles = res.data.reverse();

      if (candles.length < 50) {
        toast.error("데이터가 부족합니다 (최소 50개 캔들 필요)");
        return;
      }

      const btResult = runBacktest(candles, config.strategy, config, config.initial_capital);
      setResult(btResult);
      toast.success("백테스트 완료");
    } catch (err: any) {
      toast.error("백테스트 실패: " + (err.message || "알 수 없는 오류"));
    } finally {
      setLoading(false);
    }
  };

  const formatKRW = (n: number) =>
    new Intl.NumberFormat("ko-KR", { style: "currency", currency: "KRW", maximumFractionDigits: 0 }).format(n);

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">백테스트</h2>

      {/* Config */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">백테스트 설정</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">마켓</label>
            <input className="input-field" value={config.market} onChange={(e) => setConfig({ ...config, market: e.target.value })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">전략</label>
            <select className="input-field" value={config.strategy} onChange={(e) => setConfig({ ...config, strategy: e.target.value })}>
              <option value="trend">추세추종 (MA+RSI)</option>
              <option value="rsi">RSI 전략</option>
              <option value="dca">DCA</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">캔들 주기</label>
            <select className="input-field" value={config.interval} onChange={(e) => setConfig({ ...config, interval: e.target.value })}>
              <option value="minutes/60">1시간</option>
              <option value="minutes/240">4시간</option>
              <option value="days">일봉</option>
              <option value="weeks">주봉</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">초기 자본 (원)</label>
            <input type="number" className="input-field" value={config.initial_capital} onChange={(e) => setConfig({ ...config, initial_capital: Number(e.target.value) })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">단기 MA</label>
            <input type="number" className="input-field" value={config.short_ma} onChange={(e) => setConfig({ ...config, short_ma: Number(e.target.value) })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">장기 MA</label>
            <input type="number" className="input-field" value={config.long_ma} onChange={(e) => setConfig({ ...config, long_ma: Number(e.target.value) })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">RSI 기간</label>
            <input type="number" className="input-field" value={config.rsi_period} onChange={(e) => setConfig({ ...config, rsi_period: Number(e.target.value) })} />
          </div>
          <div>
            <label className="block text-sm text-gray-400 mb-1">캔들 수</label>
            <input type="number" className="input-field" value={config.count} onChange={(e) => setConfig({ ...config, count: Number(e.target.value) })} />
          </div>
        </div>
        <button
          onClick={handleRun}
          disabled={loading}
          className="btn-primary mt-4 flex items-center gap-2"
        >
          {loading ? (
            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white" />
          ) : (
            <Play size={16} />
          )}
          백테스트 실행
        </button>
      </div>

      {/* Results */}
      {result && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="card">
              <p className="text-xs text-gray-500">총 수익</p>
              <p className={`text-xl font-bold ${result.totalReturn >= 0 ? "text-up" : "text-down"}`}>
                {formatKRW(result.totalReturn)}
              </p>
              <p className={`text-sm ${result.totalReturnPct >= 0 ? "text-up" : "text-down"}`}>
                {result.totalReturnPct >= 0 ? "+" : ""}{result.totalReturnPct.toFixed(2)}%
              </p>
            </div>
            <div className="card">
              <p className="text-xs text-gray-500">승률</p>
              <p className="text-xl font-bold">{result.winRate.toFixed(1)}%</p>
              <p className="text-sm text-gray-400">{result.wins}W / {result.losses}L</p>
            </div>
            <div className="card">
              <p className="text-xs text-gray-500">최대 낙폭</p>
              <p className="text-xl font-bold text-down">-{result.maxDrawdown.toFixed(2)}%</p>
            </div>
            <div className="card">
              <p className="text-xs text-gray-500">샤프 비율</p>
              <p className="text-xl font-bold">{result.sharpeRatio.toFixed(2)}</p>
            </div>
          </div>

          {/* Equity curve */}
          <div className="card">
            <h3 className="text-lg font-semibold mb-4">자산 곡선</h3>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={result.equityCurve}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="date" stroke="#6b7280" fontSize={11} interval="preserveStartEnd" />
                <YAxis stroke="#6b7280" fontSize={11} tickFormatter={(v) => `${(v / 1000000).toFixed(1)}M`} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#1f2937", border: "1px solid #374151", borderRadius: "8px" }}
                  formatter={(value: number) => [formatKRW(value), "자산"]}
                />
                <ReferenceLine y={config.initial_capital} stroke="#6b7280" strokeDasharray="3 3" />
                <Line type="monotone" dataKey="equity" stroke="#3b82f6" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          {/* Trade log */}
          <div className="card">
            <h3 className="text-lg font-semibold mb-4">거래 기록 (최근 50건)</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-gray-400 border-b border-gray-800">
                    <th className="text-left pb-2">날짜</th>
                    <th className="text-left pb-2">유형</th>
                    <th className="text-right pb-2">가격</th>
                    <th className="text-left pb-2">사유</th>
                  </tr>
                </thead>
                <tbody>
                  {result.tradeLog.map((t, i) => (
                    <tr key={i} className="border-b border-gray-800/50">
                      <td className="py-1.5 text-gray-400">{t.date}</td>
                      <td className={`py-1.5 ${t.action === "매수" ? "text-up" : "text-down"}`}>{t.action}</td>
                      <td className="py-1.5 text-right">{t.price.toLocaleString()}</td>
                      <td className="py-1.5 text-gray-400 text-xs">{t.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {!result && (
        <div className="card text-center py-12">
          <FlaskConical size={48} className="mx-auto text-gray-600 mb-4" />
          <p className="text-gray-400">백테스트를 설정하고 실행하세요.</p>
          <p className="text-gray-500 text-sm mt-1">과거 데이터를 기반으로 전략의 성과를 시뮬레이션합니다.</p>
        </div>
      )}
    </div>
  );
}

export default function BacktestPage() {
  return (
    <AuthGuard>
      <BacktestContent />
    </AuthGuard>
  );
}
