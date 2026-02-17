"use client";

import { useEffect, useRef, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { marketApi } from "@/lib/api";
import { useTickerStream } from "@/hooks/useWebSocket";
import { RealtimeIndicator } from "@/components/RealtimeIndicator";
import { LoadingSpinner, EmptyState } from "@/components/LoadingSpinner";
import type { MarketInfo } from "@/types";

function TradingChart({ market }: { market: string }) {
  const chartRef = useRef<HTMLDivElement>(null);
  const [candles, setCandles] = useState<any[]>([]);
  const [interval, setInterval] = useState("minutes/1");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    marketApi
      .candles(market, interval, 200)
      .then((r) => setCandles(r.data.reverse()))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [market, interval]);

  useEffect(() => {
    if (!chartRef.current || candles.length === 0) return;
    const canvas = document.createElement("canvas");
    const container = chartRef.current;
    canvas.width = container.clientWidth;
    canvas.height = 400;
    container.innerHTML = "";
    container.appendChild(canvas);

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    const padding = { top: 20, right: 60, bottom: 30, left: 10 };
    const chartW = w - padding.left - padding.right;
    const chartH = h - padding.top - padding.bottom;

    const prices = candles.map((c) => [c.low_price, c.high_price, c.opening_price, c.trade_price]).flat();
    const minPrice = Math.min(...prices);
    const maxPrice = Math.max(...prices);
    const priceRange = maxPrice - minPrice || 1;

    const candleW = Math.max(1, (chartW / candles.length) - 1);

    const toY = (price: number) => padding.top + chartH - ((price - minPrice) / priceRange) * chartH;

    // Background
    ctx.fillStyle = "#111827";
    ctx.fillRect(0, 0, w, h);

    // Grid lines
    ctx.strokeStyle = "#1f2937";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 5; i++) {
      const y = padding.top + (chartH / 5) * i;
      ctx.beginPath();
      ctx.moveTo(padding.left, y);
      ctx.lineTo(w - padding.right, y);
      ctx.stroke();

      const price = maxPrice - (priceRange / 5) * i;
      ctx.fillStyle = "#6b7280";
      ctx.font = "11px monospace";
      ctx.textAlign = "left";
      ctx.fillText(price.toLocaleString(), w - padding.right + 5, y + 4);
    }

    // Volume bars (bottom 15% of chart)
    const volumes = candles.map((c) => c.candle_acc_trade_volume || 0);
    const maxVol = Math.max(...volumes) || 1;
    const volH = chartH * 0.15;

    candles.forEach((c, i) => {
      const x = padding.left + i * (candleW + 1);
      const isUp = c.trade_price >= c.opening_price;
      const vol = c.candle_acc_trade_volume || 0;
      const barH = (vol / maxVol) * volH;

      ctx.fillStyle = isUp ? "rgba(239, 68, 68, 0.3)" : "rgba(59, 130, 246, 0.3)";
      ctx.fillRect(x, h - padding.bottom - barH, candleW, barH);
    });

    // Candles
    candles.forEach((c, i) => {
      const x = padding.left + i * (candleW + 1);
      const isUp = c.trade_price >= c.opening_price;
      const color = isUp ? "#ef4444" : "#3b82f6";

      // Wick
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x + candleW / 2, toY(c.high_price));
      ctx.lineTo(x + candleW / 2, toY(c.low_price));
      ctx.stroke();

      // Body
      const bodyTop = toY(Math.max(c.opening_price, c.trade_price));
      const bodyBottom = toY(Math.min(c.opening_price, c.trade_price));
      const bodyH = Math.max(1, bodyBottom - bodyTop);

      ctx.fillStyle = color;
      ctx.fillRect(x, bodyTop, candleW, bodyH);
    });

    // Moving averages (MA7, MA25)
    const drawMA = (period: number, color: string) => {
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.beginPath();
      let started = false;
      for (let i = period - 1; i < candles.length; i++) {
        let sum = 0;
        for (let j = i - period + 1; j <= i; j++) sum += candles[j].trade_price;
        const ma = sum / period;
        const x = padding.left + i * (candleW + 1) + candleW / 2;
        const y = toY(ma);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    };
    drawMA(7, "#f59e0b");
    drawMA(25, "#8b5cf6");

    // Latest price line
    const lastPrice = candles[candles.length - 1].trade_price;
    const lastY = toY(lastPrice);
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = "#6b7280";
    ctx.beginPath();
    ctx.moveTo(padding.left, lastY);
    ctx.lineTo(w - padding.right, lastY);
    ctx.stroke();
    ctx.setLineDash([]);

    // Latest price label
    ctx.fillStyle = candles[candles.length - 1].trade_price >= candles[candles.length - 1].opening_price ? "#ef4444" : "#3b82f6";
    ctx.fillRect(w - padding.right, lastY - 8, padding.right, 16);
    ctx.fillStyle = "#fff";
    ctx.font = "10px monospace";
    ctx.textAlign = "left";
    ctx.fillText(lastPrice.toLocaleString(), w - padding.right + 3, lastY + 3);
  }, [candles]);

  return (
    <div>
      <div className="flex gap-2 mb-4 flex-wrap">
        {[
          { label: "1분", value: "minutes/1" },
          { label: "3분", value: "minutes/3" },
          { label: "5분", value: "minutes/5" },
          { label: "15분", value: "minutes/15" },
          { label: "1시간", value: "minutes/60" },
          { label: "4시간", value: "minutes/240" },
          { label: "일", value: "days" },
          { label: "주", value: "weeks" },
        ].map((item) => (
          <button
            key={item.value}
            onClick={() => setInterval(item.value)}
            className={`px-3 py-1 rounded text-sm transition-colors ${
              interval === item.value
                ? "bg-primary-600 text-white"
                : "bg-gray-800 text-gray-400 hover:bg-gray-700"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>
      {loading ? (
        <LoadingSpinner />
      ) : (
        <div ref={chartRef} className="rounded-lg overflow-hidden" />
      )}
      <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-yellow-500 inline-block" /> MA7</span>
        <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-purple-500 inline-block" /> MA25</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 bg-red-500 inline-block rounded-sm" /> 양봉</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 bg-blue-500 inline-block rounded-sm" /> 음봉</span>
      </div>
    </div>
  );
}

function LiveTickerBar({ market }: { market: string }) {
  const { ticker, isConnected } = useTickerStream(market);

  if (!ticker) return null;

  const changeRate = (ticker.signed_change_rate ?? 0) * 100;
  const isUp = changeRate >= 0;

  return (
    <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
      <div className="card">
        <div className="flex items-center gap-2 mb-1">
          <p className="text-xs text-gray-500">현재가</p>
          <RealtimeIndicator connected={isConnected} />
        </div>
        <p className={`text-xl font-bold ${isUp ? "text-up" : "text-down"}`}>
          {ticker.trade_price?.toLocaleString()}원
        </p>
      </div>
      <div className="card">
        <p className="text-xs text-gray-500">변동률</p>
        <p className={`text-xl font-bold ${isUp ? "text-up" : "text-down"}`}>
          {isUp ? "+" : ""}{changeRate.toFixed(2)}%
        </p>
      </div>
      <div className="card">
        <p className="text-xs text-gray-500">고가</p>
        <p className="text-xl font-bold">{ticker.high_price?.toLocaleString()}</p>
      </div>
      <div className="card">
        <p className="text-xs text-gray-500">저가</p>
        <p className="text-xl font-bold">{ticker.low_price?.toLocaleString()}</p>
      </div>
      <div className="card">
        <p className="text-xs text-gray-500">거래량(24h)</p>
        <p className="text-xl font-bold">{ticker.acc_trade_volume_24h?.toFixed(2)}</p>
      </div>
    </div>
  );
}

function ChartsContent() {
  const [markets, setMarkets] = useState<MarketInfo[]>([]);
  const [selectedMarket, setSelectedMarket] = useState("KRW-BTC");
  const [orderbook, setOrderbook] = useState<any>(null);

  useEffect(() => {
    marketApi.markets().then((r) => setMarkets(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    const fetchData = () => {
      marketApi.orderbook(selectedMarket).then((r) => setOrderbook(r.data?.[0])).catch(() => {});
    };
    fetchData();
    const timer = window.setInterval(fetchData, 3000);
    return () => clearInterval(timer);
  }, [selectedMarket]);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <h2 className="text-2xl font-bold">실시간 차트</h2>
        <select
          className="input-field w-48"
          value={selectedMarket}
          onChange={(e) => setSelectedMarket(e.target.value)}
        >
          {markets.map((m) => (
            <option key={m.market} value={m.market}>
              {m.korean_name} ({m.market})
            </option>
          ))}
        </select>
      </div>

      {/* Live ticker via WebSocket */}
      <LiveTickerBar market={selectedMarket} />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Chart */}
        <div className="card lg:col-span-3">
          <TradingChart market={selectedMarket} />
        </div>

        {/* Orderbook */}
        <div className="card">
          <h3 className="text-sm font-semibold mb-3">호가</h3>
          {orderbook?.orderbook_units ? (
            <div className="space-y-0.5 text-xs font-mono">
              {orderbook.orderbook_units
                .slice(0, 10)
                .reverse()
                .map((u: any, i: number) => {
                  const maxSize = Math.max(
                    ...orderbook.orderbook_units.map((x: any) => Math.max(x.ask_size, x.bid_size))
                  );
                  const askPct = (u.ask_size / maxSize) * 100;
                  return (
                    <div key={`ask-${i}`} className="flex justify-between text-down relative">
                      <div
                        className="absolute inset-0 bg-blue-500/10 rounded-sm"
                        style={{ width: `${askPct}%`, right: 0, left: "auto" }}
                      />
                      <span className="relative z-10">{u.ask_price?.toLocaleString()}</span>
                      <span className="relative z-10">{u.ask_size?.toFixed(4)}</span>
                    </div>
                  );
                })}
              <div className="border-t border-gray-700 my-1" />
              {orderbook.orderbook_units.slice(0, 10).map((u: any, i: number) => {
                const maxSize = Math.max(
                  ...orderbook.orderbook_units.map((x: any) => Math.max(x.ask_size, x.bid_size))
                );
                const bidPct = (u.bid_size / maxSize) * 100;
                return (
                  <div key={`bid-${i}`} className="flex justify-between text-up relative">
                    <div
                      className="absolute inset-0 bg-red-500/10 rounded-sm"
                      style={{ width: `${bidPct}%` }}
                    />
                    <span className="relative z-10">{u.bid_price?.toLocaleString()}</span>
                    <span className="relative z-10">{u.bid_size?.toFixed(4)}</span>
                  </div>
                );
              })}
              <div className="border-t border-gray-700 mt-2 pt-2 text-gray-500">
                <div className="flex justify-between">
                  <span>총 매수</span>
                  <span>{orderbook.total_bid_size?.toFixed(4)}</span>
                </div>
                <div className="flex justify-between">
                  <span>총 매도</span>
                  <span>{orderbook.total_ask_size?.toFixed(4)}</span>
                </div>
              </div>
            </div>
          ) : (
            <LoadingSpinner size="sm" />
          )}
        </div>
      </div>
    </div>
  );
}

export default function ChartsPage() {
  return (
    <AuthGuard>
      <ChartsContent />
    </AuthGuard>
  );
}
