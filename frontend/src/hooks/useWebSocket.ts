import { useCallback, useEffect, useRef, useState } from 'react';

export type WsStatus = 'connecting' | 'open' | 'closed' | 'reconnecting';

export interface UseWebSocketOptions {
  /** Disable the connection attempt entirely (e.g. no active project yet). */
  enabled?: boolean;
  maxBackoffMs?: number;
}

export interface UseWebSocketResult<T> {
  status: WsStatus;
  lastEvent: T | null;
  events: T[];
  reconnectAttempt: number;
  send: (data: unknown) => void;
}

/**
 * Generic reconnecting WebSocket hook used by the Download Manager to listen
 * to /ws/downloads/{project_id}. Uses exponential backoff and never fakes
 * progress: if the socket cannot connect, `status` stays `reconnecting` and
 * callers must show a genuine "reconnecting" indicator instead of simulating
 * data.
 */
export function useWebSocket<T = unknown>(path: string | null, options: UseWebSocketOptions = {}): UseWebSocketResult<T> {
  const { enabled = true, maxBackoffMs = 30000 } = options;
  const [status, setStatus] = useState<WsStatus>('connecting');
  const [lastEvent, setLastEvent] = useState<T | null>(null);
  const [events, setEvents] = useState<T[]>([]);
  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  const socketRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const attemptRef = useRef(0);
  const closedByUserRef = useRef(false);

  const connect = useCallback(() => {
    if (!enabled || !path) return;
    closedByUserRef.current = false;
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${protocol}://${window.location.host}${path}`;
    setStatus(attemptRef.current === 0 ? 'connecting' : 'reconnecting');

    let socket: WebSocket;
    try {
      socket = new WebSocket(url);
    } catch {
      scheduleReconnect();
      return;
    }
    socketRef.current = socket;

    socket.onopen = () => {
      attemptRef.current = 0;
      setReconnectAttempt(0);
      setStatus('open');
    };

    socket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as T;
        setLastEvent(parsed);
        setEvents((prev) => [...prev.slice(-199), parsed]);
      } catch {
        // Non-JSON payload: ignore rather than crash the UI.
      }
    };

    socket.onclose = () => {
      setStatus('closed');
      if (!closedByUserRef.current) {
        scheduleReconnect();
      }
    };

    socket.onerror = () => {
      socket.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, path]);

  function scheduleReconnect() {
    attemptRef.current += 1;
    setReconnectAttempt(attemptRef.current);
    setStatus('reconnecting');
    const backoff = Math.min(1000 * 2 ** attemptRef.current, maxBackoffMs);
    timerRef.current = setTimeout(connect, backoff);
  }

  useEffect(() => {
    if (!enabled || !path) {
      setStatus('closed');
      return;
    }
    connect();
    return () => {
      closedByUserRef.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      socketRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, path]);

  const send = useCallback((data: unknown) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(typeof data === 'string' ? data : JSON.stringify(data));
    }
  }, []);

  return { status, lastEvent, events, reconnectAttempt, send };
}
