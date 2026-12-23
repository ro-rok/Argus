/**
 * The recorded run, drawn in depth.
 *
 * Layers stand at real depths in front of one camera. While the camera moves
 * they are in perspective; when it stops, each is a plain 2D position and
 * scale, so text at rest is flat and sharp. React renders the content once and
 * this module only writes transform, opacity and visibility, so scrolling
 * never re-renders a component.
 */

export type StageView = "answer" | "evidence" | "timeline";
export const STAGE_VIEWS: readonly StageView[] = ["answer", "evidence", "timeline"];

type Layer = "sheet" | "claims" | "records" | "rest" | "history" | "now";
const LAYERS: readonly Layer[] = ["sheet", "claims", "records", "rest", "history", "now"];
/** Layers a reader can reach in each view. The rest are inert. */
const REACHABLE: Record<StageView, readonly Layer[]> = {
  answer: ["sheet"],
  evidence: ["claims", "records", "rest"],
  timeline: ["history", "now"],
};

type Place = [x: number, y: number, depth: number, opacity: number];
interface Pose {
  layers: Record<Layer, Place>;
  separation: number;
  unfolded: number;
  deck: number;
  rx: number;
  ry: number;
}
interface Swing {
  rx: number;
  ry: number;
  gap: number;
  crane: boolean;
}

const LENS = 1500;
const MOVE_MS = 860;
const COLUMN_WEIGHT: Record<string, number> = { context: 1.15, evidence: 1.5, explanation: 1.2 };

const clamp = (value: number, min = 0, max = 1) => Math.max(min, Math.min(max, value));
const mix = (a: number, b: number, f: number) => a + (b - a) * f;
const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

/** Maps scroll progress (0 to 1) onto the three views (0 to 2), holding
 * still around each one so it can be read. */
export function scrollToStage(progress: number): number {
  const p = clamp(progress) * 2;
  const hold = (x: number) => {
    const u = clamp((x - 0.22) / 0.56);
    return u * u * (3 - 2 * u);
  };
  return p < 1 ? hold(p) : 1 + hold(p - 1);
}

export const stageViewAt = (position: number): StageView => STAGE_VIEWS[Math.round(clamp(position, 0, 2))];

export interface TimelineLayout {
  boxes: [x: number, y: number, width: number, height: number][];
  headings: [x: number, y: number, width: number][];
  detail: [x: number, y: number, width: number, height: number];
}

/**
 * One column per chapter while the rows stay readable; otherwise the steps
 * flow down and across. The selected step's detail takes the free space.
 */
export function layoutTimeline(chapters: { key: string; steps: number[] }[], width: number, height: number): TimelineLayout {
  const gap = 10;
  const boxes: TimelineLayout["boxes"] = [];
  const headings: TimelineLayout["headings"] = [];
  const rows = Math.max(...chapters.map((chapter) => chapter.steps.length));
  const rowHeight = Math.min(58, (height - 30) / rows);
  const tail = chapters.slice(-3);
  const used = Math.max(...tail.map((chapter) => chapter.steps.length));
  const free = height - 30 - used * rowHeight - 14;

  if (rowHeight >= 44 && free >= 230 && width >= 1080) {
    const total = chapters.reduce((sum, chapter) => sum + (COLUMN_WEIGHT[chapter.key] ?? 1), 0);
    let x = 0;
    chapters.forEach((chapter, column) => {
      const w = ((width - gap * (chapters.length - 1)) * (COLUMN_WEIGHT[chapter.key] ?? 1)) / total;
      headings[column] = [x, 0, w];
      chapter.steps.forEach((step, row) => {
        boxes[step] = [x, 28 + row * rowHeight, w, rowHeight - 6];
      });
      x += w + gap;
    });
    const left = headings[Math.max(0, chapters.length - 3)][0];
    return { boxes, headings, detail: [left, 38 + used * rowHeight, width - left, free] };
  }

  const area = width * 0.68;
  const columns = Math.max(2, Math.floor(area / 270));
  const items = chapters.flatMap((chapter, heading) => [{ heading, step: -1 }, ...chapter.steps.map((step) => ({ heading: -1, step }))]);
  let perColumn = Math.ceil(items.length / columns);
  let places: [number, number][] = [];
  for (; ; perColumn += 1) {
    places = [];
    let column = 0;
    let row = 0;
    for (const item of items) {
      if (row >= perColumn || (item.heading >= 0 && row > 0 && row >= perColumn - 1)) {
        column += 1;
        row = 0;
      }
      places.push([column, row]);
      row += 1;
    }
    if (column < columns) break;
  }
  const h = Math.min(60, height / perColumn);
  const w = (area - gap * (columns - 1)) / columns;
  items.forEach((item, index) => {
    const x = places[index][0] * (w + gap);
    const y = places[index][1] * h;
    if (item.heading >= 0) headings[item.heading] = [x, y + h - 26, w];
    else boxes[item.step] = [x, y, w, h - 6];
  });
  return { boxes, headings, detail: [width * 0.71, 0, width * 0.29, height] };
}

export interface StageMotion {
  go: (view: StageView, instant?: boolean) => void;
  track: (position: number) => void;
  destroy: () => void;
}

export function createStageMotion(
  scene: HTMLElement,
  chapters: { key: string; steps: number[] }[],
  claimCount: number,
  prefersStill: () => boolean,
): StageMotion {
  const layerOf = (name: Layer) => scene.querySelector<HTMLElement>(`[data-layer="${name}"]`)!;
  const layers = Object.fromEntries(LAYERS.map((name) => [name, layerOf(name)])) as Record<Layer, HTMLElement>;
  const deck = scene.querySelector<HTMLElement>(".deck")!;
  const cards = Array.from(deck.children) as HTMLElement[];
  const cover = scene.querySelector<HTMLElement>(".cover")!;
  const plates = Array.from(scene.querySelectorAll<HTMLElement>(".plate"));
  const headings = Array.from(scene.querySelectorAll<HTMLElement>(".cell-h"));

  let width = 0;
  let height = 0;
  let view: StageView = "answer";
  let pose: Pose | null = null;
  let frame = 0;
  let tracking = false;
  let layout: TimelineLayout = { boxes: [], headings: [], detail: [0, 0, 400, 300] };
  let cardWidth = 480;
  let cardHeight = 250;
  let front = 0;
  let rise = 0;
  let separation = -1;

  /** Where each layer rests in a view: x, y, scale and opacity on screen. */
  function rests(target: StageView): Pose {
    const top = Math.round(height * 0.17);
    const [nx, ny] = layout.detail;
    const offstage: Place = [nx + 60, ny + height * 0.4, 1.05, 0];
    if (target === "answer") {
      return {
        layers: {
          sheet: [0, 0, 1, 1], claims: [width * 0.05, top, 0.93, 0], records: [width * 0.05, top, 0.93, 0],
          rest: [width * 0.84, top, 0.93, 0], history: [0, 0, 1, 0], now: offstage,
        },
        separation: 0, unfolded: 0, deck: 1, rx: 0, ry: 0,
      };
    }
    if (target === "evidence") {
      return {
        layers: {
          sheet: [-width * 0.62, -height * 0.12, 1.45, 0], claims: [0, 0, 1, 1], records: [width * 0.385, 0, 1, 1],
          rest: [width * 0.805, 0, 0.93, 1], history: [0, 0, 1, 0], now: offstage,
        },
        separation: 1, unfolded: 0.12, deck: 0, rx: 0, ry: 0,
      };
    }
    return {
      layers: {
        sheet: [-width * 0.05, height * 1.05, 1.4, 0], claims: [width * 0.3, height * 1.02, 1.3, 0], records: [width * 0.36, height * 0.96, 1.15, 0],
        rest: [width * 0.84, height * 0.9, 1.05, 0], history: [0, 0, 1, 1], now: [nx, ny, 1, 1],
      },
      separation: 1, unfolded: 1, deck: 0, rx: 0, ry: 0,
    };
  }

  /** The same place in camera space, so perspective lands on it exactly. */
  function lift(rest: Pose): Pose {
    const ox = width / 2;
    const oy = height * 0.42;
    const lifted = { ...rest, layers: { ...rest.layers } };
    for (const name of LAYERS) {
      const [x, y, scale, opacity] = rest.layers[name];
      lifted.layers[name] = [ox + (x - ox) / scale, oy + (y - oy) / scale, LENS * (1 - 1 / scale), opacity];
    }
    return lifted;
  }

  function blend(a: Pose, b: Pose, f: number, swing: Swing): Pose {
    const e = ease(f);
    const bulge = Math.sin(Math.PI * e);
    const deckOpacity = mix(a.deck, b.deck, e);
    const next: Pose = {
      layers: { ...a.layers },
      separation: mix(a.separation, b.separation, e),
      unfolded: mix(a.unfolded, b.unfolded, e),
      deck: swing.crane ? Math.max(deckOpacity, clamp(bulge * 1.6)) : deckOpacity,
      rx: mix(a.rx, 0, e) + swing.rx * bulge,
      ry: mix(a.ry, 0, e) + swing.ry * bulge,
    };
    for (const name of LAYERS) {
      const from = a.layers[name];
      const to = b.layers[name];
      let opacity = to[3];
      if (to[3] < from[3]) opacity = mix(from[3], to[3], swing.crane ? clamp(e * 2.3) : clamp((e - 0.7) / 0.3));
      else if (to[3] > from[3]) opacity = mix(from[3], to[3], swing.crane ? clamp((e - 0.55) / 0.45) : clamp(e / 0.3));
      next.layers[name] = [
        mix(from[0], to[0], e),
        mix(from[1], to[1], e),
        mix(from[2], to[2], e) - (name === "records" ? swing.gap * bulge : 0),
        opacity,
      ];
    }
    return next;
  }

  /** A swing to the side for evidence, a crane upward for the timeline. */
  function swingBetween(from: StageView, to: StageView): Swing {
    const direction = Math.sign(STAGE_VIEWS.indexOf(to) - STAGE_VIEWS.indexOf(from));
    const crane = to === "timeline" || from === "timeline";
    return { ry: (crane ? 4 : -17) * direction, rx: crane ? 11 * direction : 2, gap: crane ? 60 : 300, crane };
  }

  function show(element: HTMLElement, opacity: number) {
    element.style.opacity = opacity.toFixed(3);
    element.style.visibility = opacity < 0.02 ? "hidden" : "visible";
  }

  function setSeparation(value: number) {
    const rounded = Math.round(value * 40) / 40;
    if (rounded === separation) return;
    separation = rounded;
    layers.claims.style.setProperty("--sep", String(rounded));
    layers.records.style.setProperty("--sep", String(rounded));
  }

  /** Every step stands behind the one after it. Opening the timeline lays
   * each one on its own place. */
  function poseDeck(unfolded: number, opacity: number, ry = 0) {
    show(deck, opacity);
    const e = ease(clamp(unfolded));
    show(cover, opacity * clamp(1 - e * 4));
    cover.style.transform = `translate(${(width * 0.455).toFixed(1)}px,${front.toFixed(1)}px) skewY(-4deg)`;
    if (opacity < 0.02) return;
    const count = cards.length;
    for (let index = 0; index < count; index += 1) {
      const depth = count - index;
      const scale = 1 / (1 + depth * 0.055);
      const along = (1 - 0.962 ** depth) / (1 - 0.962 ** count);
      const x = width * (0.455 + 0.385 * along) - ry * depth * 1.1;
      const y = front - rise * along;
      const box = layout.boxes[index];
      const sx = mix(scale, box[2] / cardWidth, e);
      const sy = mix(scale, box[3] / cardHeight, e);
      cards[index].style.transform =
        `translate(${mix(x, box[0], e).toFixed(1)}px,${mix(y, box[1], e).toFixed(1)}px) skewY(${(-4 * (1 - e)).toFixed(2)}deg) scale(${sx.toFixed(4)},${sy.toFixed(4)})`;
    }
  }

  function near(target: StageView) {
    if (scene.dataset.near === target) return;
    scene.dataset.near = target;
    for (const name of LAYERS) layers[name].inert = !REACHABLE[target].includes(name);
    cover.inert = target !== "answer";
  }

  function draw(next: Pose) {
    pose = next;
    const ox = width / 2;
    const oy = height * 0.42;
    for (const name of LAYERS) {
      const [x, y, z, opacity] = next.layers[name];
      layers[name].style.transform =
        `translate3d(${ox}px,${oy}px,-300px) rotateX(${next.rx.toFixed(3)}deg) rotateY(${next.ry.toFixed(3)}deg) translate3d(${(x - ox).toFixed(2)}px,${(y - oy).toFixed(2)}px,${(z + 300).toFixed(2)}px)`;
      show(layers[name], opacity);
    }
    setSeparation(next.separation);
    poseDeck(next.unfolded, next.deck, next.ry);
  }

  function settle() {
    cancelAnimationFrame(frame);
    frame = 0;
    // Nothing is measured while the narrow layout hides the scene.
    if (width === 0) return;
    const rest = rests(view);
    pose = lift(rest);
    scene.dataset.settled = "true";
    near(view);
    for (const name of LAYERS) {
      const [x, y, scale, opacity] = rest.layers[name];
      layers[name].style.transform = `translate(${Math.round(x)}px,${Math.round(y)}px)${scale === 1 ? "" : ` scale(${scale})`}`;
      show(layers[name], opacity);
    }
    setSeparation(rest.separation);
    poseDeck(rest.unfolded, rest.deck);
  }

  function fly(from: Pose, swing: Swing) {
    cancelAnimationFrame(frame);
    scene.dataset.settled = "false";
    const target = lift(rests(view));
    const started = performance.now();
    const step = (now: number) => {
      const f = clamp((now - started) / MOVE_MS);
      if (f >= 1) {
        settle();
        return;
      }
      if (f > 0.45) near(view);
      draw(blend(from, target, f, swing));
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  }

  function place(element: HTMLElement, [x, y, w]: readonly number[], h?: number) {
    element.style.left = `${x.toFixed(1)}px`;
    element.style.top = `${y.toFixed(1)}px`;
    element.style.width = `${w.toFixed(1)}px`;
    if (h !== undefined) element.style.height = `${h.toFixed(1)}px`;
  }

  function size() {
    const nextWidth = scene.clientWidth;
    const nextHeight = scene.clientHeight;
    // Hidden by the narrow layout: keep the last good measure.
    if (nextWidth === 0 || nextHeight === 0 || (nextWidth === width && nextHeight === height)) return;
    width = nextWidth;
    height = nextHeight;
    const rowHeight = Math.min((height - 24 - 12 * (claimCount - 1)) / Math.max(1, claimCount), 150);
    layout = layoutTimeline(chapters, width, height);
    layout.boxes.forEach((box, index) => place(plates[index], box, box[3]));
    layout.headings.forEach((heading, index) => place(headings[index], heading));
    cardWidth = width * 0.365;
    cardHeight = clamp(height * 0.47, 168, 270);
    front = height - cardHeight - 10;
    rise = front + 178;
    const set = (name: string, value: string) => scene.style.setProperty(`--${name}`, value);
    set("rh", `${rowHeight}px`);
    set("gapw", `${width * 0.06}px`);
    set("sw", `${width * 0.42}px`);
    set("cw", `${width * 0.345}px`);
    set("qw", `${width * 0.21}px`);
    set("nw", `${layout.detail[2]}px`);
    set("nh", `${layout.detail[3]}px`);
    set("dw", `${cardWidth}px`);
    set("dh", `${cardHeight}px`);
    set("ts", Math.min(1, (rise * 0.038) / (1 - 0.962 ** cards.length) / 33).toFixed(3));
    scene.dataset.tight = rowHeight < 66 ? "2" : rowHeight < 94 ? "1" : "0";
    if (!frame) settle();
    scene.dataset.ready = "true";
  }

  const observer = new ResizeObserver(size);
  observer.observe(scene);
  size();

  return {
    go(target, instant = false) {
      tracking = false;
      if (target === view && !frame && scene.dataset.settled === "true") return;
      const from = view;
      view = target;
      if (instant || prefersStill() || !pose || width === 0) settle();
      else if (target !== from || !frame) fly(pose, swingBetween(from, target));
    },
    track(position) {
      // A button press finishes its own move before scroll takes over again.
      if (width === 0 || (frame && !tracking)) return;
      tracking = true;
      const index = Math.min(1, Math.floor(position));
      const f = position - index;
      view = stageViewAt(position);
      if (f < 0.002 || f > 0.998) {
        settle();
        return;
      }
      const from = STAGE_VIEWS[index];
      const to = STAGE_VIEWS[index + 1];
      scene.dataset.settled = "false";
      near(view);
      draw(blend(lift(rests(from)), lift(rests(to)), f, swingBetween(from, to)));
    },
    destroy() {
      cancelAnimationFrame(frame);
      observer.disconnect();
    },
  };
}
