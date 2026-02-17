"use client";

import { useEffect, useRef, useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import { marketApi } from "@/lib/api";
import type { MarketInfo, Ticker } from "@/types";

function TradingChart({ market }: { market: string }) {
  const chartRef = useRef<HTMLDivElement>(null);
  const [candles, setCandles] = useState<any[]>([]);
  const [interval, setInterval] = useState("minutes/1");

  useEffect(() => {
    marketApi
      .candles(market, interval, 200)
      .then((r) => setCandles(r.data.reverse()))
      .catch(() => {});
  }, [market, interval]);

  // Simple canvas-based candlestick chart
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
  }, [candles]);

  return (
    <div>
      <div className="flex gap-2 mb-4">
        {[
          { label: "1분", value: "minutes/1" },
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
            className={`px-3 py-1 rounded text-sm ${
              interval === item.value
                ? "bg-primary-600 text-white"
                : "bg-gray-800 text-gray-400 hover:bg-gray-700"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div ref={chartRef} className="rounded-lg overflow-hidden" />
    </div>
  );
}

function ChartsContent() {
  const [markets, setMarkets] = useState<MarketInfo[]>([]);
  const [selectedMarket, setSelectedMarket] = useState("KRW-BTC");
  const [ticker, setTicker] = useState<any>(null);
  const [orderbook, setOrderbook] = useState<any>(null);

  useEffect(() => {
    marketApi.markets().then((r) => setMarkets(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    const fetchTicker = () => {
      marketApi.tickers(selectedMarket).then((r) => setTicker(r.data?.[0])).catch(() => {});
      marketApi.orderbook(selectedMarket).then((r) => setOrderbook(r.data?.[0])).catch(() => {});
    };
    fetchTicker();
    const timer = window.setInterval(fetchTicker, 5000);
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

      {/* Ticker info */}
      {ticker && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="card">
            <p className="text-xs text-gray-500">현재가</p>
            <p className={`text-xl font-bold ${ticker.signed_change_rate >= 0 ? "text-up" : "text-down"}`}>
              {ticker.trade_price?.toLocaleString()}원
            </p>
          </div>
          <div className="card">
            <p className="text-xs text-gray-500">변동률</p>
            <p className={`text-xl font-bold ${ticker.signed_change_rate >= 0 ? "text-up" : "text-down"}`}>
              {(ticker.signed_change_rate * 100).toFixed(2)}%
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
      )}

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
                .map((u: any, i: number) => (
                  <div key={`ask-${i}`} className="flex justify-between text-down">
                    <span>{u.ask_price?.toLocaleString()}</span>
                    <span>{u.ask_size?.toFixed(4)}</span>
                  </div>
                ))}
              <div className="border-t border-gray-700 my-1" />
              {orderbook.orderbook_units.slice(0, 10).map((u: any, i: number) => (
                <div key={`bid-${i}`} className="flex justify-between text-up">
                  <span>{u.bid_price?.toLocaleString()}</span>
                  <span>{u.bid_size?.toFixed(4)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-gray-500">호가 데이터 로딩 중...</p>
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
