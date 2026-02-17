"use client";

import { Wifi, WifiOff } from "lucide-react";

export function RealtimeIndicator({ connected }: { connected: boolean }) {
  return (
    <div className="flex items-center gap-1.5 text-xs">
      {connected ? (
        <>
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
          </span>
          <span className="text-green-400">실시간</span>
        </>
      ) : (
        <>
          <WifiOff size={12} className="text-gray-500" />
          <span className="text-gray-500">연결 끊김</span>
        </>
      )}
    </div>
  );
}
