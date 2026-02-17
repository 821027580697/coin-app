"use client";

import { useEffect, useRef, useState, useCallback } from "react";

interface UseWebSocketOptions {
  url: string;
  enabled?: boolean;
  reconnectInterval?: number;
  maxReconnects?: number;
  onMessage?: (data: any) => void;
  onConnect?: () => void;
  onDisconnect?: () => void;
}

interface UseWebSocketReturn {
  isConnected: boolean;
  lastMessage: any;
  reconnectCount: number;
  send: (data: any) => void;
}

export function useWebSocket({
  url,
  enabled = true,
  reconnectInterval = 3000,
  maxReconnects = 10,
  onMessage,
  onConnect,
  onDisconnect,
}: UseWebSocketOptions): UseWebSocketReturn {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<any>(null);
  const [reconnectCount, setReconnectCount] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<NodeJS.Timeout | null>(null);

  const connect = useCallback(() => {
    if (!enabled || typeof window === "undefined") return;

    try {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const host = window.location.host;
      const fullUrl = url.startsWith("ws") ? url : `${protocol}//${host}${url}`;

      const ws = new WebSocket(fullUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setIsConnected(true);
        setReconnectCount(0);
        onConnect?.();
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type !== "heartbeat") {
            setLastMessage(data);
            onMessage?.(data);
          }
        } catch {
          setLastMessage(event.data);
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        onDisconnect?.();

        if (reconnectCount < maxReconnects && enabled) {
          reconnectTimerRef.current = setTimeout(() => {
            setReconnectCount((c) => c + 1);
            connect();
          }, reconnectInterval);
        }
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch (err) {
      console.error("WebSocket connection error:", err);
    }
  }, [url, enabled, reconnectInterval, maxReconnects, reconnectCount, onMessage, onConnect, onDisconnect]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [url, enabled]);

  const send = useCallback((data: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(typeof data === "string" ? data : JSON.stringify(data));
    }
  }, []);

  return { isConnected, lastMessage, reconnectCount, send };
}

/**
 * Hook for real-time ticker updates via WebSocket.
 */
export function useTickerStream(market: string) {
  const [ticker, setTicker] = useState<any>(null);

  const { isConnected } = useWebSocket({
    url: `/ws/ticker/${market}`,
    enabled: !!market,
    onMessage: (data) => {
      if (data.type === "ticker") {
        setTicker(data.data);
      }
    },
  });

  return { ticker, isConnected };
}

/**
 * Hook for authenticated user notifications via WebSocket.
 */
export function useUserNotifications() {
  const [events, setEvents] = useState<any[]>([]);

  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;

  const { isConnected } = useWebSocket({
    url: `/ws/user?token=${token || ""}`,
    enabled: !!token,
    onMessage: (data) => {
      if (data.type !== "heartbeat") {
        setEvents((prev) => [data, ...prev].slice(0, 50));
      }
    },
  });

  return { events, isConnected };
}
