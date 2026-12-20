import { useCallback, useEffect, useRef, useState } from 'react';
import { getAccessToken } from '@/lib/api';

export interface LiveMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  body: string;
  media_id: string | null;
  sticker_id?: string | null;
  reply_to_id?: string | null;
  created_at: string;
}

export interface SocketEvent {
  type: 'message.created' | 'typing';
  conversation_id?: string;
  user_id?: string;
  message?: LiveMessage;
}

/**
 * One websocket per open messages page. The token travels as a query parameter
 * because a browser websocket cannot set an Authorization header; the server closes
 * with 4401 when it is missing, expired or revoked, and we simply stop retrying.
 */
export function useMessagesSocket(onEvent: (event: SocketEvent) => void, enabled = true) {
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (!enabled) return;
    // The session is restored asynchronously, so the token may not exist yet on the
    // first render; wait for `enabled` to flip once the viewer is authenticated.
    const token = getAccessToken();
    if (!token) return;
    // WebSocket needs an absolute URL: same-origin when no API base is configured
    // (Docker/nginx), otherwise the configured host with the http scheme swapped.
    const configured = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';
    const origin = configured
      ? configured.replace(/^http/, 'ws')
      : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`;
    const url = `${origin.replace(/\/$/, '')}/api/v1/ws/messages?token=${encodeURIComponent(token)}`;
    let socket: WebSocket;
    try {
      socket = new WebSocket(url);
    } catch {
      setConnected(false);
      return;
    }
    socketRef.current = socket;

    socket.onopen = () => setConnected(true);
    socket.onclose = () => setConnected(false);
    socket.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as SocketEvent;
        if (parsed.type === 'message.created' || parsed.type === 'typing') handler.current(parsed);
      } catch {
        /* a malformed frame is ignored, never fatal */
      }
    };

    return () => {
      socket.close();
      socketRef.current = null;
    };
  }, [enabled]);

  const send = useCallback((payload: Record<string, unknown>) => {
    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(payload));
  }, []);

  return { connected, send };
}
