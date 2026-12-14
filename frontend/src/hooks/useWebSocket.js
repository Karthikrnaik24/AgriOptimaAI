import { useCallback, useEffect, useRef, useState } from 'react';
import { SimulationSocketClient } from '../api/socket';

export function useWebSocket() {
  const [connectionState, setConnectionState] = useState('connecting');
  const [transportError, setTransportError] = useState(null);
  const clientRef = useRef(null);
  const frameHandlerRef = useRef(null);

  const setFrameHandler = useCallback((fn) => {
    frameHandlerRef.current = fn;
  }, []);

  useEffect(() => {
    const client = new SimulationSocketClient({
      onFrame: (frame) => {
        setTransportError(null);
        frameHandlerRef.current?.(frame);
      },
      onStatusChange: (status) => {
        setConnectionState(status);
      },
      onError: (message) => {
        setTransportError(message);
      },
    });
    clientRef.current = client;
    client.connect();

    return () => {
      client.disconnect();
      clientRef.current = null;
    };
  }, []);

  const sendCommand = useCallback((command) => {
    if (!clientRef.current) {
      throw new Error('WebSocket client unavailable.');
    }
    clientRef.current.sendCommand(command);
  }, []);

  const reconnect = useCallback(() => {
    setTransportError(null);
    clientRef.current?.connect();
  }, []);

  return {
    connectionState,
    transportError,
    sendCommand,
    reconnect,
    setFrameHandler,
  };
}
