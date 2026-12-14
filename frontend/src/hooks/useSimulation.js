import { useCallback, useEffect, useState } from 'react';
import { useWebSocket } from './useWebSocket';

function appendStepPoint(prevHistory, algoState) {
  if (!algoState) return prevHistory;
  const point = {
    evaluation: algoState.evaluations_used,
    best_cost: algoState.best_cost,
    mean_cost: algoState.mean_cost,
    worst_cost: algoState.worst_cost ?? algoState.mean_cost,
    diversity_std: algoState.diversity_std ?? 0,
    total_water_m3: algoState.water_consumption_m3,
    moisture_satisfaction_pct: algoState.moisture_satisfaction_pct,
    phase: algoState.phase,
    iteration: algoState.iteration_or_generation,
  };

  if (prevHistory.length > 0 && prevHistory[prevHistory.length - 1].evaluation === point.evaluation) {
    // Evaluation count unchanged (e.g., GA SELECTION/CROSSOVER/MUTATION); keep exact array ref
    // so memoized charts do not re-render unnecessarily.
    return prevHistory;
  }
  const appended = [...prevHistory, point];
  if (appended.length <= 220) {
    return appended;
  }
  // Keep first point, evenly decimate middle, and always preserve latest point
  const compressed = [appended[0]];
  const step = Math.ceil((appended.length - 2) / 180);
  for (let i = 1; i < appended.length - 1; i += step) {
    compressed.push(appended[i]);
  }
  compressed.push(appended[appended.length - 1]);
  return compressed;
}

export function useSimulation(mode) {
  const { connectionState, transportError, sendCommand, reconnect, setFrameHandler } = useWebSocket();

  const [frame, setFrame] = useState(null);
  const [sessionError, setSessionError] = useState(null);
  const [bfoStepHistory, setBfoStepHistory] = useState([]);
  const [gaStepHistory, setGaStepHistory] = useState([]);
  const [speedMs, setSpeedMs] = useState(120);

  const handleFrame = useCallback((incoming) => {
    if (incoming.type === 'error') {
      setSessionError(incoming.message || 'Simulation error');
      return;
    }

    setSessionError(null);
    setFrame(incoming);

    if (incoming.session_status === 'initialized' || incoming.session_status === 'reset') {
      setBfoStepHistory(incoming.bfo ? appendStepPoint([], incoming.bfo) : []);
      setGaStepHistory(incoming.ga ? appendStepPoint([], incoming.ga) : []);
      return;
    }

    if (incoming.type === 'frame') {
      if (incoming.bfo) {
        setBfoStepHistory((prev) => appendStepPoint(prev, incoming.bfo));
      }
      if (incoming.ga) {
        setGaStepHistory((prev) => appendStepPoint(prev, incoming.ga));
      }
    }
  }, []);

  useEffect(() => {
    setFrameHandler(handleFrame);
  }, [handleFrame, setFrameHandler]);

  const dispatch = useCallback(
    (payload) => {
      try {
        setSessionError(null);
        sendCommand(payload);
      } catch (err) {
        setSessionError(err.message || 'Unable to send command to WebSocket.');
      }
    },
    [sendCommand]
  );

  const initialize = useCallback(
    ({ scenarioId, customScenario = null, seed = 42, maxEvaluations = 2000, bfoConfig = null, gaConfig = null, intervalMs = speedMs }) => {
      dispatch({
        action: 'INIT',
        mode,
        scenario_id: scenarioId,
        custom_scenario: customScenario,
        seed,
        max_evaluations: maxEvaluations,
        bfo_config: bfoConfig,
        ga_config: gaConfig,
        interval_ms: intervalMs,
      });
    },
    [dispatch, mode, speedMs]
  );

  const play = useCallback(() => dispatch({ action: 'PLAY' }), [dispatch]);
  const pause = useCallback(() => dispatch({ action: 'PAUSE' }), [dispatch]);
  const step = useCallback(() => dispatch({ action: 'STEP' }), [dispatch]);
  const reset = useCallback(() => dispatch({ action: 'RESET' }), [dispatch]);

  const updateSpeed = useCallback(
    (intervalMs) => {
      setSpeedMs(intervalMs);
      if (frame && connectionState === 'connected') {
        dispatch({ action: 'UPDATE_SPEED', interval_ms: intervalMs });
      }
    },
    [connectionState, dispatch, frame]
  );

  const algoState = mode === 'bfo' ? frame?.bfo : mode === 'ga' ? frame?.ga : null;
  const sessionStatus = frame?.session_status || 'idle';
  const isInitialized = Boolean(frame && sessionStatus !== 'error');
  const isPlaying = sessionStatus === 'playing' && !frame?.is_completed;
  const isCompleted = Boolean(frame?.is_completed);

  return {
    connectionState,
    transportError,
    sessionError,
    frame,
    algoState,
    bfoStepHistory,
    gaStepHistory,
    speedMs,
    sessionStatus,
    isInitialized,
    isPlaying,
    isCompleted,
    initialize,
    play,
    pause,
    step,
    reset,
    updateSpeed,
    reconnect,
  };
}
