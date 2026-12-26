"use client";

import { useEffect, useState } from "react";

export const SPEEDS = [1, 2, 4] as const;

/** One cursor over `count` time steps, playing at five steps a second at 1x. */
export function usePlayback(count: number, initial: number) {
  const [position, setPosition] = useState(initial);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<(typeof SPEEDS)[number]>(1);
  const playhead = Math.min(Math.max(0, position), Math.max(0, count - 1));

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => {
      setPosition((current) => {
        if (current >= count - 1) {
          setPlaying(false);
          return current;
        }
        return current + 1;
      });
    }, 200 / speed);
    return () => clearInterval(timer);
  }, [playing, count, speed]);

  const toggle = () => {
    if (!playing && playhead >= count - 1) setPosition(0);
    setPlaying(!playing);
  };
  return { playhead, seek: setPosition, playing, toggle, speed, setSpeed };
}
