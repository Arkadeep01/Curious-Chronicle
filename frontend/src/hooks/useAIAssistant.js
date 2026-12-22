import { useCallback, useEffect, useRef, useState } from "react";
import { generateWriting, normalizeAIRequestError } from "../services/aiService";

export default function useAIAssistant() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const mountedRef = useRef(true);
  const inFlightRef = useRef(false);
  const abortRef = useRef(null);
  const lastRef = useRef(null);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
      abortRef.current = null;
      inFlightRef.current = false;
    };
  }, []);

  const run = useCallback(async (action, payload) => {
    if (!action || !payload || inFlightRef.current) return null;
    inFlightRef.current = true;
    lastRef.current = { action, payload };
    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoading(true);
    setError(null);
    setData(null);
    try {
      const result = await generateWriting(action, payload, { signal: controller.signal });
      if (controller.signal.aborted) return null;
      if (mountedRef.current && abortRef.current === controller) {
        setData(result);
        setIsLoading(false);
      }
      return result;
    } catch (caught) {
      if (controller.signal.aborted) return null;
      if (mountedRef.current && abortRef.current === controller) {
        setError(normalizeAIRequestError(caught));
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
    if (!lastRef.current || inFlightRef.current) return Promise.resolve(null);
    return run(lastRef.current.action, lastRef.current.payload);
  }, [run]);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    inFlightRef.current = false;
    lastRef.current = null;
    if (mountedRef.current) {
      setData(null);
      setError(null);
      setIsLoading(false);
    }
  }, []);

  return { data, error, isLoading, output: data?.output || "", run, retry, reset };
}
