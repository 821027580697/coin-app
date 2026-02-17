export interface User {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  is_2fa_enabled: boolean;
  telegram_chat_id: string | null;
  created_at: string;
}

export interface ApiKey {
  id: number;
  exchange: string;
  label: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Strategy {
  id: number;
  name: string;
  strategy_type: "grid" | "dca" | "trend" | "scalping" | "ai";
  status: "idle" | "running" | "paused" | "stopped" | "error";
  market: string;
  parameters: string;
  max_investment: number;
  stop_loss_pct: number | null;
  take_profit_pct: number | null;
  total_profit: number;
  total_trades: number;
  win_rate: number;
  is_active: boolean;
  started_at: string | null;
  created_at: string;
}

export interface Order {
  id: number;
  upbit_order_id: string | null;
  market: string;
  side: "buy" | "sell";
  order_type: "limit" | "market";
  price: number | null;
  volume: number;
  executed_volume: number;
  avg_price: number | null;
  status: string;
  fee: number;
  created_at: string;
  executed_at: string | null;
}

export interface Trade {
  id: number;
  market: string;
  side: "buy" | "sell";
  price: number;
  volume: number;
  total_krw: number;
  fee: number;
  profit_loss: number | null;
  profit_loss_pct: number | null;
  executed_at: string;
}

export interface Alert {
  id: number;
  alert_type: string;
  channel: string;
  title: string;
  message: string;
  market: string | null;
  target_price: number | null;
  is_read: boolean;
  is_sent: boolean;
  is_active: boolean;
  created_at: string;
  triggered_at: string | null;
}

export interface PortfolioSummary {
  total_krw: number;
  total_asset_value: number;
  daily_profit_loss: number;
  daily_profit_loss_pct: number;
  cumulative_profit_loss: number;
  cumulative_profit_loss_pct: number;
  holdings: string;
}

export interface Ticker {
  market: string;
  trade_price: number;
  signed_change_rate: number;
  signed_change_price: number;
  acc_trade_volume_24h: number;
  acc_trade_price_24h: number;
  high_price: number;
  low_price: number;
  opening_price: number;
}

export interface Candle {
  market: string;
  candle_date_time_kst: string;
  opening_price: number;
  high_price: number;
  low_price: number;
  trade_price: number;
  candle_acc_trade_volume: number;
}

export interface MarketInfo {
  market: string;
  korean_name: string;
  english_name: string;
}
