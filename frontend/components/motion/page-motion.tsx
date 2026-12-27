"use client";

import { useEffect, useLayoutEffect, useRef, type HTMLAttributes } from "react";
import { motionDuration, motionEasing } from "@/lib/motion/tokens";

/** Lists and grids longer than this move as one block, so a page never turns into a queue. */
const LIST_MAX = 24;
/** The most places a block waits in line before it starts. */
const STAGGER_MAX = 8;
const STAGGER_MS = 70;
const RISE: Keyframe[] = [
  { opacity: 0, translate: "0 26px" },
  { opacity: 1, translate: "0 0" },
];
const TIMING = {
  duration: motionDuration.narrative * 1000,
  easing: `cubic-bezier(${motionEasing.editorial.join(", ")})`,
};

/** A plain wrapper is looked through, so its contents arrive one after another. */
function isWrapper(element: Element): boolean {
  if (element.hasAttribute("data-motion-group")) return true;
  if (element.tagName !== "DIV" && element.tagName !== "SECTION") return false;
  const classes = element.getAttribute("class") ?? "";
  if (/(^|\s)(border|rounded\S*|bg-\S+)(\s|$)/.test(classes)) return false;
  return element.childElementCount > 0 && (classes === "" || /(^|\s)(flex-col|band|space-y-\S+|p[bty]-\S+)(\s|$)/.test(classes));
}

function blocksOf(root: Element, depth = 0, found: Element[] = []): Element[] {
  for (const child of Array.from(root.children)) {
    if (child.tagName === "TEMPLATE" || child.tagName === "SCRIPT") continue;
    const classes = child.getAttribute("class") ?? "";
    const isList = child.tagName === "UL" || child.tagName === "OL" || /(^|\s)grid(\s|$)/.test(classes);
    if (isList && child.childElementCount > 0 && child.childElementCount <= LIST_MAX) found.push(...Array.from(child.children));
    else if (depth < 4 && isWrapper(child)) blocksOf(child, depth + 1, found);
    else found.push(child);
  }
  return found;
}

/** False until the first page has taken over from the server's markup. */
let hydrated = false;
const useBeforePaint = typeof window === "undefined" ? useEffect : useLayoutEffect;

type PageMotionProps = HTMLAttributes<HTMLDivElement> & {
  /** Mark each block `data-seen` once it has arrived, so a stylesheet can play
   * a drawing inside it. Only for markup that is all on the server. */
  marks?: boolean;
};

/**
 * Makes a page's blocks rise into place as the reader reaches them, and lets
 * content that arrives later do the same. It animates through the Web
 * Animations API, so it leaves the markup alone while React is still taking it
 * over. Nothing already on screen is hidden on first load, and with reduced
 * motion it does nothing at all.
 */
export function PageMotion({ children, marks = false, ...props }: PageMotionProps) {
  const ref = useRef<HTMLDivElement | null>(null);

  useBeforePaint(() => {
    const root = ref.current;
    const firstLoad = !hydrated;
    hydrated = true;
    if (!root || typeof IntersectionObserver === "undefined" || typeof root.animate !== "function") return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches !== false) return;

    const known = new WeakSet<Element>();
    const held = new Map<Element, Animation>();
    const running = new Set<Animation>();
    const seen = (element: Element) => {
      if (marks) element.setAttribute("data-seen", "");
    };
    const play = (element: Element, animation: Animation, order: number) => {
      animation.effect?.updateTiming({ delay: Math.min(order, STAGGER_MAX) * STAGGER_MS });
      running.add(animation);
      // A finished entrance leaves no transform behind to interfere with sticky or fixed content.
      animation.onfinish = () => {
        running.delete(animation);
        animation.cancel();
      };
      animation.play();
      seen(element);
    };
    const prepare = (element: Element) => {
      const animation = element.animate(RISE, { ...TIMING, fill: "both" });
      animation.pause();
      return animation;
    };
    const observer = new IntersectionObserver(
      (entries) => {
        entries
          .filter((entry) => entry.isIntersecting)
          .forEach((entry, order) => {
            const animation = held.get(entry.target);
            observer.unobserve(entry.target);
            held.delete(entry.target);
            if (animation) play(entry.target, animation, order);
          });
      },
      { rootMargin: "0px 0px -6% 0px" },
    );

    const scan = (arriving: boolean) => {
      let order = 0;
      for (const block of blocksOf(root)) {
        if (known.has(block)) continue;
        known.add(block);
        if (block.getBoundingClientRect().top >= window.innerHeight * 0.94) {
          held.set(block, prepare(block));
          observer.observe(block);
        } else if (arriving) {
          play(block, prepare(block), order++);
        } else {
          seen(block);
        }
      }
    };

    scan(!firstLoad);
    const mutations = new MutationObserver(() => scan(true));
    mutations.observe(root, { childList: true, subtree: true });

    return () => {
      mutations.disconnect();
      observer.disconnect();
      held.forEach((animation) => animation.cancel());
      running.forEach((animation) => animation.cancel());
    };
  }, [marks]);

  return (
    <div ref={ref} data-motion="" {...props}>
      {children}
    </div>
  );
}
