import "@testing-library/jest-dom/vitest";
import { afterEach, vi } from "vitest";
import { cleanup } from "@testing-library/react";

afterEach(() => {
  cleanup();
});

// jsdom does not implement matchMedia -- motion/react's useReducedMotion()
// and any future responsive-hooks rely on it.
if (!window.matchMedia) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

// jsdom does not implement ResizeObserver -- Base UI's Popup/Sheet/Dialog
// positioning logic reads it.
if (!("ResizeObserver" in window)) {
  class MockResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  // @ts-expect-error -- test polyfill
  window.ResizeObserver = MockResizeObserver;
}

// jsdom does not implement IntersectionObserver -- `useInViewOnce()` (the
// homepage hero's autoplay-on-scroll-into-view trigger) reads it. jsdom has
// no real layout, so this mock fires "already intersecting" immediately on
// observe(), which is the sensible default for a test environment; a test
// that needs to assert pre-intersection behavior can override this per-case.
if (!("IntersectionObserver" in window)) {
  class MockIntersectionObserver implements IntersectionObserver {
    readonly root = null;
    readonly rootMargin = "";
    readonly thresholds: ReadonlyArray<number> = [];
    private callback: IntersectionObserverCallback;

    constructor(callback: IntersectionObserverCallback) {
      this.callback = callback;
    }

    observe(target: Element) {
      this.callback(
        [{ isIntersecting: true, target } as IntersectionObserverEntry],
        this,
      );
    }
    unobserve() {}
    disconnect() {}
    takeRecords(): IntersectionObserverEntry[] {
      return [];
    }
  }
  // @ts-expect-error -- test polyfill
  window.IntersectionObserver = MockIntersectionObserver;
}

if (!Element.prototype.scrollIntoView) {
  Element.prototype.scrollIntoView = () => {};
}

if (!("hasPointerCapture" in Element.prototype)) {
  // @ts-expect-error -- test polyfill
  Element.prototype.hasPointerCapture = () => false;
}
if (!("setPointerCapture" in Element.prototype)) {
  // @ts-expect-error -- test polyfill
  Element.prototype.setPointerCapture = () => {};
}
if (!("releasePointerCapture" in Element.prototype)) {
  // @ts-expect-error -- test polyfill
  Element.prototype.releasePointerCapture = () => {};
}
