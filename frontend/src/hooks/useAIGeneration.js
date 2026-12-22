import { useCallback, useEffect, useRef, useState } from "react";

import {
  generateTitles as requestTitleSuggestions,
  normalizeAIRequestError,
} from "../services/aiService";

function useAIGeneration() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  const mountedRef = useRef(true);
  const inFlightRef = useRef(false);
  const abortRef = useRef(null);
  const lastPayloadRef = useRef(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
      abortRef.current = null;
      inFlightRef.current = false;
    };
  }, []);

  const run = useCallback(async (payload) => {
    if (!payload || inFlightRef.current) return null;

    inFlightRef.current = true;
    lastPayloadRef.current = payload;
    const controller = new AbortController();
    abortRef.current = controller;

    setIsLoading(true);
    setError(null);
    setData(null);

    try {
      const result = await requestTitleSuggestions(payload, {
        signal: controller.signal,
      });
      if (controller.signal.aborted) return null;
      if (mountedRef.current && abortRef.current === controller) {
        setData(result);
        setIsLoading(false);
      }
      return result;
    } catch (caught) {
      if (controller.signal.aborted) return null;
      if (mountedRef.current && abortRef.current === controller) {
        setError(
          normalizeAIRequestError(caught),
        );
        setData(null);
        setIsLoading(false);
      }
      return null;
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        inFlightRef.current = false;
      }
    }
  }, []);

  const retry = useCallback(() => {
    if (!lastPayloadRef.current || inFlightRef.current) {
      return Promise.resolve(null);
    }
    return run(lastPayloadRef.current);
  }, [run]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    inFlightRef.current = false;
    lastPayloadRef.current = null;
    if (mountedRef.current) {
      setData(null);
      setError(null);
      setIsLoading(false);
    }
  }, []);

  return {
    data,
    error,
    isLoading,
    suggestions: data?.suggestions || [],
    run,
    retry,
    reset,
  };
}

export default useAIGeneration;
