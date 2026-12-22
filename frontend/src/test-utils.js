import { act } from "react";
import { createRoot } from "react-dom/client";

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

export function renderElement(element) {
  const container = document.createElement("div");
  document.body.appendChild(container);
  const root = createRoot(container);

  act(() => {
    root.render(element);
  });

  return {
    container,
    root,
    rerender(nextElement) {
      act(() => {
        root.render(nextElement);
      });
    },
    unmount() {
      act(() => {
        root.unmount();
      });
      container.remove();
    },
  };
}

export function setNativeValue(element, value) {
  let prototype = HTMLInputElement.prototype;
  if (element instanceof HTMLTextAreaElement) {
    prototype = HTMLTextAreaElement.prototype;
  } else if (element instanceof HTMLSelectElement) {
    prototype = HTMLSelectElement.prototype;
  }
  const descriptor = Object.getOwnPropertyDescriptor(prototype, "value");
  descriptor.set.call(element, value);
}

export function changeValue(element, value, eventType = "input") {
  act(() => {
    setNativeValue(element, value);
    element.dispatchEvent(new Event(eventType, { bubbles: true }));
  });
}

export function clickElement(element) {
  act(() => {
    element.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    element.click();
  });
}

export async function flushAsync() {
  await act(async () => {
    await Promise.resolve();
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

export async function waitFor(assertion, { timeout = 1000, interval = 20 } = {}) {
  const start = Date.now();
  let lastError;

  while (Date.now() - start < timeout) {
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, interval));
    });

    try {
      assertion();
      return;
    } catch (error) {
      lastError = error;
    }
  }

  if (lastError) throw lastError;
  throw new Error("waitFor timed out");
}
