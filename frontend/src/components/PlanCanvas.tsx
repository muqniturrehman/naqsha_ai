// Interactive plan editor built on react-konva.
//
// ONE interface, no modes (CLAUDE.md): clicking + dragging is the "simple"
// path; precise typed values live in the right Inspector on the same screen.
//
// What the plan shows (architectural drawing conventions):
//   - the road band, the plot with its open lawn / back yard,
//   - solid walls (9" outer, 4.5" inner) drawn as poché around each room,
//   - floor finishes per room type, stair treads, furniture symbols,
//   - door leaves with swing arcs, windows as triple lines,
//   - overall dimension lines and the provisional setback lines.
//
// Interactions:
//   - Click a room / door / furniture piece to select it.
//   - Drag a room to move it; drop it onto another room to SWAP the two.
//   - Drag an edge handle to move that wall: rooms on the other side of a
//     shared wall shrink or grow with it, so the plan never gets holes or
//     overlaps.
//   - Drag furniture anywhere; R rotates, Delete removes (useKeybindings).
//   - Drop a room or furniture chip from the right panel onto the plan.
//
// Walls and openings are regenerated server-side by useLiveCheck after each
// commit; until they arrive we hide the (stale) doors and windows.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Arc, Circle, Group, Layer, Line, Rect, Stage, Text } from 'react-konva';
import type Konva from 'konva';
import { useStore } from '@/state/store';
import type { Furniture1, Plan, Room, RoomType } from '@/types/plan';
import { ftToFtIn, sqFt } from '@/lib/format';
import {
  addRoom,
  defaultRoomName,
  getRoomRect,
  neighbourRects,
  resizeWithNeighbours,
  snapMoveRect,
  snapResizeRect,
  swapRooms,
  updateRoomRect,
} from '@/lib/edit';
import {
  fitScale,
  openingCentre,
  openings,
  roomBounds,
  rooms as planRooms,
  wallAngleDeg,
  walls,
  type Rect as FtRect,
} from '@/lib/geometry';
import {
  catalogueItem,
  itemRect,
  makeItem,
  placeItemAt,
  rot,
  roomAt,
  type FurnitureKind,
} from '@/lib/furniture';
import { floorFor, grassImage, PATTERN_FT, PATTERN_PX } from '@/lib/floorPatterns2d';
import { wallsFresh } from '@/lib/wallSig';
import { FurnitureSymbol } from './editor/FurnitureSymbol';
import { PendingEditBanner } from './editor/PendingEditBanner';

const PAD = 56;
const HANDLE = 14; // px
const EXT_WALL = 0.75; // ft (9")
const INT_WALL = 0.375; // ft (4.5")
const WALL_COLOR = '#2b2b2b';
const OPEN_AIR: RoomType[] = ['car_porch', 'open_courtyard', 'lawn'];
// Provisional setbacks (rules/lda_5marla.yaml, verified: false).
const FRONT_SETBACK_FT = 5;
const REAR_SETBACK_FT = 4;
type EdgeName = 'left' | 'right' | 'top' | 'bottom';

type DragState =
  | { kind: 'move'; roomId: string; rect: FtRect; swapWith: string | null }
  | { kind: 'edge'; roomId: string; rect: FtRect; edge: EdgeName; neighbours: Record<string, FtRect> };

export function PlanCanvas() {
  const plan = useStore((s) => s.plan);
  const commit = useStore((s) => s.commit);
  const plot = useStore((s) => s.plot);
  const select = useStore((s) => s.select);
  const selection = useStore((s) => s.editor.selection);
  const view = useStore((s) => s.editor.view);
  const gridFt = useStore((s) => s.editor.gridFt);
  const snapEnabled = useStore((s) => s.editor.snapEnabled);
  const affected = useStore((s) => s.highlightedAffected);
  const report = useStore((s) => s.report);
  const pending = useStore((s) => s.nl.pending);
  const readOnly = useStore((s) => s.ui.readOnly);
  const hasHighlight = (affected?.room_ids?.length ?? 0) > 0;

  const containerRef = useRef<HTMLDivElement | null>(null);
  const [size, setSize] = useState({ w: 800, h: 600 });
  const [drag, setDrag] = useState<DragState | null>(null);
  const [furnDrag, setFurnDrag] = useState<{ id: string; x: number; y: number } | null>(null);
  const [hoverRoom, setHoverRoom] = useState<string | null>(null);
  const stageRef = useRef<Konva.Stage | null>(null);
  // View navigation: zoom multiplies the fit scale; pan shifts the plot in px.
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const panDrag = useRef<{ sx: number; sy: number; px: number; py: number; moved: boolean } | null>(null);
  // Measure tool: up to two points in feet, plus the live cursor point.
  const [measuring, setMeasuring] = useState(false);
  const [mPts, setMPts] = useState<Array<{ x: number; y: number }>>([]);
  const [mHover, setMHover] = useState<{ x: number; y: number } | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const failingRoomIds = useMemo(() => {
    const out = new Map<string, 'legal' | 'advice'>();
    if (!report) return out;
    const stamp = (f: { status: string; kind: string; affected?: { room_ids?: string[] } }) => {
      if (f.status !== 'fail') return;
      for (const id of f.affected?.room_ids ?? []) {
        const existing = out.get(id);
        if (!existing || (existing === 'advice' && f.kind === 'bylaw')) {
          out.set(id, f.kind === 'bylaw' ? 'legal' : 'advice');
        }
      }
    };
    report.legal.forEach(stamp);
    report.recommendations.forEach(stamp);
    return out;
  }, [report]);

  // Leave room above the plot for the road band and below/right for dimensions.
  const fit = useMemo(
    () => fitScale({ width_ft: plot.width_ft + 4, depth_ft: plot.depth_ft + 6 }, { x: 0, y: 0, w: size.w, h: size.h }, PAD / 2),
    [plot, size],
  );
  const scale = fit * zoom;
  const baseX = (s: number) => (size.w - plot.width_ft * s) / 2;
  const baseY = (s: number) => (size.h - plot.depth_ft * s) / 2 + 1.5 * s;
  const offsetX = baseX(scale) + pan.x;
  const offsetY = baseY(scale) + pan.y;
  const toFt = (xPx: number, yPx: number) => ({ x: (xPx - offsetX) / scale, y: (yPx - offsetY) / scale });

  const rs = plan ? planRooms(plan) : [];
  const ws = plan ? walls(plan) : [];
  const os = plan ? openings(plan) : [];
  const fs = plan?.furniture ?? [];
  const fresh = plan ? wallsFresh(plan) : false;

  function snapCtx(excludeId?: string) {
    return {
      plot,
      rooms: rs.map((r) => ({ id: r.id, rect: roomBounds(r.polygon.outer) })),
      gridFt: snapEnabled ? gridFt : 0,
      excludeId,
    };
  }

  function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    if (!plan || readOnly) return;
    const bounds = containerRef.current?.getBoundingClientRect();
    if (!bounds) return;
    const pt = toFt(e.clientX - bounds.left, e.clientY - bounds.top);
    const fk = e.dataTransfer.getData('application/x-furniture-kind') as FurnitureKind;
    if (fk) {
      const target = roomAt(plan, pt.x, pt.y);
      if (!target) return;
      const item = makeItem(target, fk, pt.x, pt.y);
      commit({ ...plan, furniture: [...(plan.furniture ?? []), item] });
      select({ kind: 'furniture', id: item.id });
      return;
    }
    const type = e.dataTransfer.getData('application/x-room-type') as RoomType;
    if (!type) return;
    const rect = { x: pt.x - 5, y: pt.y - 5, w: 10, h: 10 };
    const snapped = snapMoveRect(snapCtx(), rect);
    const next = addRoom(plan, type, snapped, defaultRoomName(type));
    const newRoom = planRooms(next).at(-1);
    commit(next);
    if (newRoom) select({ kind: 'room', id: newRoom.id });
  }

  /** Zoom keeping the plan point under (px, py) fixed on screen. */
  function zoomAt(nextZoom: number, px = size.w / 2, py = size.h / 2) {
    const z = Math.min(6, Math.max(0.5, nextZoom));
    const ft = toFt(px, py);
    const s2 = fit * z;
    setZoom(z);
    setPan({ x: px - ft.x * s2 - baseX(s2), y: py - ft.y * s2 - baseY(s2) });
  }
  function resetView() {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }

  function onWheel(e: Konva.KonvaEventObject<WheelEvent>) {
    e.evt.preventDefault();
    const p = e.target.getStage()?.getPointerPosition();
    if (!p) return;
    zoomAt(zoom * (e.evt.deltaY < 0 ? 1.12 : 1 / 1.12), p.x, p.y);
  }

  // Empty ground: drag pans the view, a plain click clears the selection.
  function onStageMouseDown(e: Konva.KonvaEventObject<MouseEvent>) {
    if (e.target !== e.target.getStage()) return;
    panDrag.current = { sx: e.evt.clientX, sy: e.evt.clientY, px: pan.x, py: pan.y, moved: false };
  }
  function onStageMouseMove(e: Konva.KonvaEventObject<MouseEvent>) {
    const d = panDrag.current;
    if (!d) return;
    const dx = e.evt.clientX - d.sx;
    const dy = e.evt.clientY - d.sy;
    if (!d.moved && Math.hypot(dx, dy) < 4) return;
    d.moved = true;
    e.target.getStage()!.container().style.cursor = 'grabbing';
    setPan({ x: d.px + dx, y: d.py + dy });
  }
  function onStageMouseUp(e: Konva.KonvaEventObject<MouseEvent>) {
    const d = panDrag.current;
    panDrag.current = null;
    if (!d) return;
    e.target.getStage()!.container().style.cursor = 'default';
    if (!d.moved) select(null);
  }

  function measurePoint(e: Konva.KonvaEventObject<MouseEvent>) {
    const p = e.target.getStage()?.getPointerPosition();
    if (!p) return null;
    const ft = toFt(p.x, p.y);
    const q = snapEnabled ? 0.5 : 0.01;
    return { x: Math.round(ft.x / q) * q, y: Math.round(ft.y / q) * q };
  }

  function toggleMeasure(on?: boolean) {
    const next = on ?? !measuring;
    setMeasuring(next);
    setMPts([]);
    setMHover(null);
  }

  // Shortcuts local to the canvas: M measure, +/- zoom, 0 fit, Esc ends measuring.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === 'm' || e.key === 'M') toggleMeasure();
      else if (e.key === 'Escape' && measuring) toggleMeasure(false);
      else if (e.key === '+' || e.key === '=') zoomAt(zoom * 1.2);
      else if (e.key === '-' || e.key === '_') zoomAt(zoom / 1.2);
      else if (e.key === '0') resetView();
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  /** Download the 2D plan as a PNG, stamped with the pre-design disclaimer. */
  function exportPng() {
    const stage = stageRef.current;
    if (!stage) return;
    const url = stage.toDataURL({ pixelRatio: 2 });
    const img = new window.Image();
    img.onload = () => {
      const band = 64;
      const c = document.createElement('canvas');
      c.width = img.width;
      c.height = img.height + band;
      const ctx = c.getContext('2d')!;
      ctx.fillStyle = '#f6f5f1';
      ctx.fillRect(0, 0, c.width, c.height);
      ctx.drawImage(img, 0, 0);
      ctx.fillStyle = '#1c1917';
      ctx.fillRect(0, img.height, c.width, band);
      ctx.fillStyle = '#fafaf9';
      ctx.font = '600 24px system-ui, sans-serif';
      ctx.textBaseline = 'middle';
      ctx.fillText(`NaqshaAI  ·  ${plot.width_ft} × ${plot.depth_ft} ft, ${plot.facing}-facing`, 24, img.height + band / 2);
      ctx.textAlign = 'right';
      ctx.font = '600 22px system-ui, sans-serif';
      ctx.fillStyle = '#fbbf24';
      ctx.fillText('Pre-design aid — not an approved drawing', c.width - 24, img.height + band / 2);
      const a = document.createElement('a');
      a.href = c.toDataURL('image/png');
      a.download = 'naqsha-plan.png';
      document.body.appendChild(a);
      a.click();
      a.remove();
    };
    img.src = url;
  }

  // ----- room move (with swap) -----
  function duringRoomDrag(roomId: string, posPx: { x: number; y: number }) {
    if (!plan) return null;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return null;
    const ft = toFt(posPx.x, posPx.y);
    const snapped = snapMoveRect(snapCtx(roomId), { x: ft.x, y: ft.y, w: rect.w, h: rect.h });
    // Swap target: the room under the dragged room's centre.
    const cx = snapped.x + snapped.w / 2;
    const cy = snapped.y + snapped.h / 2;
    let swapWith: string | null = null;
    for (const r of rs) {
      if (r.id === roomId) continue;
      const b = roomBounds(r.polygon.outer);
      if (cx > b.x && cx < b.x + b.w && cy > b.y && cy < b.y + b.h) swapWith = r.id;
    }
    setDrag({ kind: 'move', roomId, rect: snapped, swapWith });
    return snapped;
  }

  function endRoomDrag(roomId: string) {
    if (drag?.kind === 'move' && plan) {
      if (drag.swapWith) commit(swapRooms(plan, roomId, drag.swapWith));
      else commit(updateRoomRect(plan, roomId, drag.rect));
    }
    setDrag(null);
  }

  // ----- wall move (edge + neighbours) -----
  function duringEdgeDrag(roomId: string, edge: EdgeName, posPx: { x: number; y: number }) {
    if (!plan) return;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return;
    const next = snapResizeRect(snapCtx(roomId), rect, edge, toFt(posPx.x, posPx.y));
    const ns = neighbourRects(plan, roomId, edge, next);
    if (!ns) return; // a neighbour would get too small: hold the wall here
    setDrag({ kind: 'edge', roomId, rect: next, edge, neighbours: ns });
  }

  function endEdgeDrag(roomId: string) {
    if (drag?.kind === 'edge' && plan) commit(resizeWithNeighbours(plan, roomId, drag.edge, drag.rect));
    setDrag(null);
  }

  const rectFor = (roomId: string): FtRect => {
    if (drag?.roomId === roomId) return drag.rect;
    if (drag?.kind === 'edge' && drag.neighbours[roomId]) return drag.neighbours[roomId];
    const r = rs.find((x) => x.id === roomId);
    return r ? roomBounds(r.polygon.outer) : { x: 0, y: 0, w: 0, h: 0 };
  };

  // Furniture position while its room is being dragged or it is dragged itself.
  const furnRect = (f: Furniture1): FtRect => {
    const it = itemRect(f);
    if (furnDrag?.id === f.id) return { ...it, x: furnDrag.x, y: furnDrag.y };
    if (drag?.kind === 'move' && drag.roomId === f.room_id && plan) {
      const before = getRoomRect(plan, f.room_id);
      if (before) return { ...it, x: it.x + drag.rect.x - before.x, y: it.y + drag.rect.y - before.y };
    }
    return it;
  };

  const S = (ft: number) => ft * scale;
  const enclosed = rs.filter((r) => !OPEN_AIR.includes(r.type));
  const openAir = rs.filter((r) => OPEN_AIR.includes(r.type));
  const patternScale = (S(PATTERN_FT) / PATTERN_PX);
  const showOpenings = fresh && !drag;
  const yardLabel = (label: string, x: number, y: number) =>
    plan && !roomAt(plan, x, y) ? (
      <Text
        x={S(x) - 60}
        y={S(y) - 6}
        width={120}
        align="center"
        text={label}
        fontSize={10}
        letterSpacing={2}
        fill="#4d7c3a"
        listening={false}
      />
    ) : null;

  return (
    <div
      ref={containerRef}
      onDragOver={(e) => e.preventDefault()}
      onDrop={onDrop}
      className="relative h-full w-full bg-[#f6f5f1]"
    >
      {!plan && (
        <div className="absolute inset-0 flex items-center justify-center text-sm text-ink-muted">
          No plan yet — write a brief, pick a library plan, or drag a room from the palette.
        </div>
      )}
      {plan && (
        <Stage
          ref={stageRef}
          width={size.w}
          height={size.h}
          onMouseDown={onStageMouseDown}
          onMouseMove={onStageMouseMove}
          onMouseUp={onStageMouseUp}
          onMouseLeave={onStageMouseUp}
          onWheel={onWheel}
        >
          <Layer>
            <Group x={offsetX} y={offsetY}>
              {/* Road */}
              <Rect x={-S(3)} y={-S(4)} width={S(plot.width_ft + 6)} height={S(3.2)} fill="#52525b" listening={false} />
              <Line points={[-S(3), -S(2.4), S(plot.width_ft + 3), -S(2.4)]} stroke="#fafafa" strokeWidth={1.5} dash={[10, 8]} listening={false} />
              <Text
                x={0}
                y={-S(4) + 3}
                width={S(plot.width_ft)}
                align="center"
                text={`ROAD  ·  plot faces ${plot.facing}`}
                fontSize={10}
                letterSpacing={2}
                fill="#e4e4e7"
                listening={false}
              />

              {/* Plot: open ground is lawn / yard */}
              <Rect
                x={0}
                y={0}
                width={S(plot.width_ft)}
                height={S(plot.depth_ft)}
                fillPatternImage={grassImage() as unknown as HTMLImageElement}
                fillPatternScale={{ x: patternScale, y: patternScale }}
                listening={false}
              />
              {yardLabel('FRONT LAWN', frontLawnX(plan, plot), 2.5)}
              {yardLabel('BACK YARD', plot.width_ft / 2, plot.depth_ft - 2)}

              {view.grid && <GridLines widthFt={plot.width_ft} depthFt={plot.depth_ft} step={gridFt * 2} scale={scale} />}

              {/* Open-air floors first: porch, sehan, lawn */}
              {openAir.map((r) => {
                const b = rectFor(r.id);
                const fl = floorFor(r.type);
                return (
                  <Rect
                    key={`oa-${r.id}`}
                    x={S(b.x)}
                    y={S(b.y)}
                    width={S(b.w)}
                    height={S(b.h)}
                    fillPatternImage={fl.image as unknown as HTMLImageElement}
                    fillPatternScale={{ x: patternScale, y: patternScale }}
                    listening={false}
                  />
                );
              })}

              {/* Wall poché: each enclosed room grown by half an outer wall */}
              {enclosed.map((r) => {
                const b = rectFor(r.id);
                const g = EXT_WALL - INT_WALL / 2;
                return (
                  <Rect
                    key={`wall-${r.id}`}
                    x={S(b.x - g)}
                    y={S(b.y - g)}
                    width={S(b.w + 2 * g)}
                    height={S(b.h + 2 * g)}
                    fill={WALL_COLOR}
                    listening={false}
                  />
                );
              })}

              {/* Floors (the interactive part of each room) */}
              {rs.map((r) => (
                <RoomFloor
                  key={r.id}
                  room={r}
                  rect={rectFor(r.id)}
                  scale={scale}
                  patternScale={patternScale}
                  readOnly={readOnly}
                  dimmed={hasHighlight && !affected?.room_ids?.includes(r.id)}
                  onSelect={() => select({ kind: 'room', id: r.id })}
                  onDragStart={() => {
                    select({ kind: 'room', id: r.id });
                    const b = getRoomRect(plan, r.id);
                    if (b) setDrag({ kind: 'move', roomId: r.id, rect: b, swapWith: null });
                  }}
                  dragBound={(pos) => {
                    const sn = duringRoomDrag(r.id, pos);
                    return sn ? { x: S(sn.x), y: S(sn.y) } : pos;
                  }}
                  onDragEnd={() => endRoomDrag(r.id)}
                  onHover={(h) => setHoverRoom(h ? r.id : null)}
                />
              ))}

              {/* Stair treads */}
              {rs.filter((r) => r.type === 'stair').map((r) => (
                <StairTreads key={`st-${r.id}`} rect={rectFor(r.id)} scale={scale} />
              ))}

              {/* Furniture */}
              {view.furniture &&
                fs.map((f) => {
                  const it = furnRect(f);
                  const a = rot(f);
                  const turned = a % 180 !== 0;
                  const wPx = S(turned ? it.h : it.w);
                  const dPx = S(turned ? it.w : it.h);
                  const isSel = selection?.kind === 'furniture' && selection.id === f.id;
                  return (
                    <Group
                      key={f.id}
                      x={S(it.x + it.w / 2)}
                      y={S(it.y + it.h / 2)}
                      draggable={!readOnly}
                      opacity={hasHighlight ? 0.3 : 1}
                      onMouseDown={(e) => {
                        e.cancelBubble = true;
                        select({ kind: 'furniture', id: f.id });
                      }}
                      onMouseEnter={(e) => (e.target.getStage()!.container().style.cursor = readOnly ? 'default' : 'move')}
                      onMouseLeave={(e) => (e.target.getStage()!.container().style.cursor = 'default')}
                      dragBoundFunc={(pos) => {
                        const c = toFt(pos.x, pos.y);
                        const x = Math.max(0, Math.min(plot.width_ft - it.w, c.x - it.w / 2));
                        const y = Math.max(0, Math.min(plot.depth_ft - it.h, c.y - it.h / 2));
                        const sx = snapEnabled ? Math.round(x * 4) / 4 : x;
                        const sy = snapEnabled ? Math.round(y * 4) / 4 : y;
                        setFurnDrag({ id: f.id, x: sx, y: sy });
                        return { x: offsetX + S(sx + it.w / 2), y: offsetY + S(sy + it.h / 2) };
                      }}
                      onDragEnd={() => {
                        if (furnDrag && furnDrag.id === f.id) {
                          const moved = placeItemAt(f, furnDrag.x, furnDrag.y);
                          const host = roomAt(plan, furnDrag.x + it.w / 2, furnDrag.y + it.h / 2) ?? f.room_id;
                          commit({
                            ...plan,
                            furniture: (plan.furniture ?? []).map((x) => (x.id === f.id ? { ...moved, room_id: host } : x)),
                          });
                        }
                        setFurnDrag(null);
                      }}
                    >
                      <Group rotation={a}>
                        <FurnitureSymbol kind={f.kind} w={wPx} d={dPx} px={scale} selected={isSel} />
                      </Group>
                    </Group>
                  );
                })}

              {/* Doors, windows, ventilators (only while walls match the rooms) */}
              {showOpenings &&
                os.map((o) => {
                  const w = ws.find((x) => x.id === o.wall_id);
                  if (!w) return null;
                  const mid = openingCentre(w, o.offset_ft, o.width_ft);
                  const angle = wallAngleDeg(w);
                  const wPx = S(o.width_ft);
                  const isSel = selection?.kind === 'opening' && selection.id === o.id;
                  const tPx = S(w.exterior ? EXT_WALL + 0.1 : INT_WALL + 0.2);
                  // The door leaf swings into the room on the positive side of
                  // the wall's normal; exterior doors swing inwards.
                  const swingSign = w.exterior ? interiorSide(w, plot) : 1;
                  return (
                    <Group
                      key={o.id}
                      x={S(mid.x)}
                      y={S(mid.y)}
                      rotation={angle}
                      onMouseDown={(e) => {
                        e.cancelBubble = true;
                        select({ kind: 'opening', id: o.id });
                      }}
                    >
                      <Rect x={-wPx / 2} y={-tPx / 2 - 1} width={wPx} height={tPx + 2} fill="#f7f5f0" />
                      {o.kind === 'door' && (
                        <>
                          <Line
                            points={[-wPx / 2, 0, -wPx / 2, swingSign * wPx]}
                            stroke={isSel ? '#0f766e' : '#27272a'}
                            strokeWidth={isSel ? 3 : 2}
                          />
                          <Arc
                            x={-wPx / 2}
                            y={0}
                            innerRadius={wPx}
                            outerRadius={wPx}
                            angle={90}
                            rotation={swingSign > 0 ? 0 : -90}
                            stroke={isSel ? '#0f766e' : '#71717a'}
                            strokeWidth={1}
                          />
                        </>
                      )}
                      {o.kind === 'window' && (
                        <>
                          <Rect x={-wPx / 2} y={-tPx / 2} width={wPx} height={tPx} stroke={isSel ? '#0f766e' : '#27272a'} strokeWidth={1} fill="#e0f2fe" />
                          <Line points={[-wPx / 2, 0, wPx / 2, 0]} stroke="#0369a1" strokeWidth={1} />
                        </>
                      )}
                      {o.kind === 'ventilator' && (
                        <Rect x={-wPx / 2} y={-tPx / 2} width={wPx} height={tPx} stroke={isSel ? '#0f766e' : '#27272a'} strokeWidth={1} fill="#ede9fe" />
                      )}
                      {o.kind === 'opening' && (
                        <Line points={[-wPx / 2, 0, wPx / 2, 0]} stroke="#a1a1aa" strokeWidth={1} dash={[3, 3]} />
                      )}
                    </Group>
                  );
                })}

              {/* Status outlines: selection, highlight, failing rules, swap target */}
              {rs.map((r) => {
                const b = rectFor(r.id);
                const isSel = selection?.kind === 'room' && selection.id === r.id;
                const isHi = affected?.room_ids?.includes(r.id);
                const fail = failingRoomIds.get(r.id);
                const isSwap = drag?.kind === 'move' && drag.swapWith === r.id;
                const isNb = drag?.kind === 'edge' && !!drag.neighbours[r.id];
                const isHover = hoverRoom === r.id && !readOnly && !drag;
                const color = isSwap
                  ? '#7c3aed'
                  : isHi
                    ? '#e11d48'
                    : isSel || isNb
                      ? '#0f766e'
                      : fail === 'legal'
                        ? '#dc2626'
                        : fail === 'advice'
                          ? '#d97706'
                          : isHover
                            ? '#14b8a6'
                            : null;
                if (!color) return null;
                return (
                  <Rect
                    key={`ol-${r.id}`}
                    x={S(b.x) + 1}
                    y={S(b.y) + 1}
                    width={S(b.w) - 2}
                    height={S(b.h) - 2}
                    stroke={color}
                    strokeWidth={isHi ? 4 : isSwap ? 3 : isSel || isNb ? 2.5 : 2}
                    dash={isSwap || isNb ? [8, 5] : fail && !isSel && !isHi ? [6, 4] : undefined}
                    fill={isSwap ? 'rgba(124,58,237,0.10)' : undefined}
                    shadowColor={isHi ? '#e11d48' : undefined}
                    shadowBlur={isHi ? 18 : 0}
                    shadowOpacity={isHi ? 0.55 : 0}
                    listening={false}
                  />
                );
              })}

              {/* Labels */}
              {view.labels &&
                rs.map((r) => (
                  <RoomLabel
                    key={`lb-${r.id}`}
                    room={r}
                    rect={rectFor(r.id)}
                    scale={scale}
                    showDims={view.dimensions}
                    live={drag?.roomId === r.id || (drag?.kind === 'edge' && !!drag.neighbours[r.id])}
                    swapHint={drag?.kind === 'move' && drag.swapWith === r.id}
                  />
                ))}

              {/* Edge handles for the selected room */}
              {!readOnly &&
                selection?.kind === 'room' &&
                rs.some((r) => r.id === selection.id) &&
                (['left', 'right', 'top', 'bottom'] as const).map((edge) => {
                  const b = rectFor(selection.id);
                  return (
                    <EdgeHandle
                      key={edge}
                      edge={edge}
                      rect={{ x: S(b.x), y: S(b.y), w: S(b.w), h: S(b.h) }}
                      onStart={() => {
                        const r0 = getRoomRect(plan, selection.id);
                        if (r0) setDrag({ kind: 'edge', roomId: selection.id, rect: r0, edge, neighbours: {} });
                      }}
                      onMove={(p) => duringEdgeDrag(selection.id, edge, p)}
                      onEnd={() => endEdgeDrag(selection.id)}
                    />
                  );
                })}

              {/* Setback lines (provisional) */}
              {view.setbacks && (
                <>
                  <Line points={[0, S(FRONT_SETBACK_FT), S(plot.width_ft), S(FRONT_SETBACK_FT)]} stroke="#dc2626" strokeWidth={1} dash={[4, 4]} opacity={0.55} listening={false} />
                  <Line points={[0, S(plot.depth_ft - REAR_SETBACK_FT), S(plot.width_ft), S(plot.depth_ft - REAR_SETBACK_FT)]} stroke="#dc2626" strokeWidth={1} dash={[4, 4]} opacity={0.55} listening={false} />
                </>
              )}

              {/* Plot boundary + overall dimensions */}
              <Rect x={0} y={0} width={S(plot.width_ft)} height={S(plot.depth_ft)} stroke="#57534e" strokeWidth={1.5} dash={[10, 4, 2, 4]} listening={false} />
              <DimLine x1={0} y1={S(plot.depth_ft) + 16} x2={S(plot.width_ft)} y2={S(plot.depth_ft) + 16} label={ftToFtIn(plot.width_ft)} />
              <DimLine x1={S(plot.width_ft) + 16} y1={0} x2={S(plot.width_ft) + 16} y2={S(plot.depth_ft)} label={ftToFtIn(plot.depth_ft)} vertical />

              {pending && <DiffOverlay scale={scale} diff={pending.diff} />}

              <NorthArrow x={-26} y={S(plot.depth_ft) - 20} />

              {measuring && (
                <MeasureOverlay
                  pts={mHover && mPts.length === 1 ? [mPts[0], mHover] : mPts}
                  scale={scale}
                />
              )}
            </Group>
            {measuring && (
              // Transparent sheet on top so measuring never drags a room.
              <Rect
                x={0}
                y={0}
                width={size.w}
                height={size.h}
                fill="rgba(0,0,0,0.001)"
                onMouseEnter={(e) => (e.target.getStage()!.container().style.cursor = 'crosshair')}
                onMouseLeave={(e) => {
                  e.target.getStage()!.container().style.cursor = 'default';
                  setMHover(null);
                }}
                onMouseMove={(e) => setMHover(measurePoint(e))}
                onMouseDown={(e) => {
                  e.cancelBubble = true;
                  const p = measurePoint(e);
                  if (!p) return;
                  setMPts((prev) => (prev.length >= 2 ? [p] : [...prev, p]));
                }}
              />
            )}
          </Layer>
        </Stage>
      )}

      {plan && (
        <div className="absolute bottom-3 right-3 z-10 flex items-center gap-1 rounded-lg border border-stone-300 bg-white/95 p-1 text-xs shadow-sm">
          <button type="button" className="rounded px-2 py-1 hover:bg-stone-100" title="Zoom out (−)" onClick={() => zoomAt(zoom / 1.2)}>
            −
          </button>
          <span className="w-10 text-center font-mono text-stone-500" data-testid="zoom-level">
            {Math.round(zoom * 100)}%
          </span>
          <button type="button" className="rounded px-2 py-1 hover:bg-stone-100" title="Zoom in (+)" onClick={() => zoomAt(zoom * 1.2)}>
            +
          </button>
          <button type="button" className="rounded px-2 py-1 hover:bg-stone-100" title="Fit plot (0)" onClick={resetView}>
            Fit
          </button>
          <span className="mx-1 h-4 w-px bg-stone-300" />
          <button
            type="button"
            data-testid="measure-tool"
            className={`rounded px-2 py-1 ${measuring ? 'bg-stone-900 text-white' : 'hover:bg-stone-100'}`}
            title="Measure a distance (M)"
            onClick={() => toggleMeasure()}
          >
            📏 Measure
          </button>
          <button type="button" data-testid="export-png" className="rounded px-2 py-1 hover:bg-stone-100" title="Download the plan as a PNG image" onClick={exportPng}>
            ⬇ PNG
          </button>
        </div>
      )}
      {plan && measuring && (
        <div className="pointer-events-none absolute left-1/2 top-3 z-10 -translate-x-1/2 rounded-md bg-stone-900/90 px-3 py-1.5 text-xs text-white shadow">
          {mPts.length === 0 && 'Click the first point'}
          {mPts.length === 1 && 'Click the second point'}
          {mPts.length === 2 && 'Click to start a new measurement · Esc to finish'}
        </div>
      )}
      {plan && !measuring && !readOnly && (
        <div className="pointer-events-none absolute bottom-3 left-3 z-10 hidden rounded-md bg-white/85 px-2 py-1 text-[11px] text-stone-500 md:block">
          Scroll to zoom · drag empty ground to pan · M to measure
        </div>
      )}

      <PendingEditBanner />
    </div>
  );
}

/** Centre x of the widest uncovered stretch of the front strip. */
function frontLawnX(plan: Plan, plot: { width_ft: number }): number {
  let best = { x: plot.width_ft / 2, len: 0 };
  let start: number | null = null;
  for (let x = 0; x <= plot.width_ft; x += 0.5) {
    const free = x < plot.width_ft && !roomAt(plan, x + 0.25, 2.5);
    if (free && start === null) start = x;
    if (!free && start !== null) {
      if (x - start > best.len) best = { x: (start + x) / 2, len: x - start };
      start = null;
    }
  }
  return best.x;
}

/** +1 if the room interior lies on the +normal side of the wall a→b. */
function interiorSide(
  w: { a: { x: number; y: number }; b: { x: number; y: number } },
  plot: { width_ft: number; depth_ft: number },
): number {
  // Normal of a→b in screen coords (y down) rotated +90°: (-dy, dx).
  const dx = w.b.x - w.a.x;
  const dy = w.b.y - w.a.y;
  const len = Math.hypot(dx, dy) || 1;
  const nx = -dy / len;
  const ny = dx / len;
  const mx = (w.a.x + w.b.x) / 2;
  const my = (w.a.y + w.b.y) / 2;
  // Interior is towards the plot centre for boundary walls; for exterior
  // walls inside the plot (e.g. facing the lawn) the room is away from the
  // open side — approximate with the plot centre too.
  const cx = plot.width_ft / 2 - mx;
  const cy = plot.depth_ft / 2 - my;
  return nx * cx + ny * cy >= 0 ? 1 : -1;
}

function RoomFloor({
  room,
  rect,
  scale,
  patternScale,
  readOnly,
  dimmed,
  onSelect,
  onDragStart,
  dragBound,
  onDragEnd,
  onHover,
}: {
  room: Room;
  rect: FtRect;
  scale: number;
  patternScale: number;
  readOnly: boolean;
  dimmed: boolean;
  onSelect: () => void;
  onDragStart: () => void;
  dragBound: (pos: { x: number; y: number }) => { x: number; y: number };
  onDragEnd: () => void;
  onHover: (h: boolean) => void;
}) {
  const open = OPEN_AIR.includes(room.type);
  const inset = open ? 0 : INT_WALL / 2;
  const fl = floorFor(room.type);
  return (
    <Group
      x={rect.x * scale}
      y={rect.y * scale}
      draggable={!readOnly}
      opacity={dimmed ? 0.35 : 1}
      onMouseDown={(e) => {
        e.cancelBubble = true;
        if (!readOnly) onSelect();
      }}
      onMouseEnter={(e) => {
        onHover(true);
        e.target.getStage()!.container().style.cursor = readOnly ? 'default' : 'grab';
      }}
      onMouseLeave={(e) => {
        onHover(false);
        e.target.getStage()!.container().style.cursor = 'default';
      }}
      onDragStart={onDragStart}
      dragBoundFunc={dragBound}
      onDragEnd={onDragEnd}
    >
      <Rect
        x={inset * scale}
        y={inset * scale}
        width={Math.max(1, (rect.w - 2 * inset) * scale)}
        height={Math.max(1, (rect.h - 2 * inset) * scale)}
        fillPatternImage={fl.image as unknown as HTMLImageElement}
        fillPatternScale={{ x: patternScale, y: patternScale }}
        opacity={open ? 0.92 : 1}
      />
    </Group>
  );
}

function StairTreads({ rect, scale }: { rect: FtRect; scale: number }) {
  const along = rect.h >= rect.w ? 'y' : 'x';
  const L = along === 'y' ? rect.h : rect.w;
  const tread = 0.85;
  const n = Math.max(2, Math.floor((L - 1) / tread));
  const lines = [];
  for (let i = 1; i <= n; i += 1) {
    const t = 0.5 + i * tread;
    if (t >= L - 0.3) break;
    lines.push(
      along === 'y' ? (
        <Line key={i} points={[(rect.x + 0.25) * scale, (rect.y + t) * scale, (rect.x + rect.w - 0.25) * scale, (rect.y + t) * scale]} stroke="#52525b" strokeWidth={1} />
      ) : (
        <Line key={i} points={[(rect.x + t) * scale, (rect.y + 0.25) * scale, (rect.x + t) * scale, (rect.y + rect.h - 0.25) * scale]} stroke="#52525b" strokeWidth={1} />
      ),
    );
  }
  const cx = (rect.x + rect.w / 2) * scale;
  const cy = (rect.y + rect.h / 2) * scale;
  const arrow =
    along === 'y'
      ? [cx, (rect.y + rect.h - 0.8) * scale, cx, (rect.y + 1) * scale]
      : [(rect.x + 0.8) * scale, cy, (rect.x + rect.w - 1) * scale, cy];
  return (
    <Group listening={false}>
      {lines}
      <Line points={arrow} stroke="#0f766e" strokeWidth={1.5} />
      <Line
        points={
          along === 'y'
            ? [cx - 5, (rect.y + 1) * scale + 7, cx, (rect.y + 1) * scale, cx + 5, (rect.y + 1) * scale + 7]
            : [(rect.x + rect.w - 1) * scale - 7, cy - 5, (rect.x + rect.w - 1) * scale, cy, (rect.x + rect.w - 1) * scale - 7, cy + 5]
        }
        stroke="#0f766e"
        strokeWidth={1.5}
      />
      <Text
        x={cx - 12}
        y={along === 'y' ? (rect.y + rect.h - 0.8) * scale + 2 : cy + 4}
        text="UP"
        fontSize={9}
        fontStyle="700"
        fill="#0f766e"
      />
    </Group>
  );
}

function RoomLabel({
  room,
  rect,
  scale,
  showDims,
  live,
  swapHint,
}: {
  room: Room;
  rect: FtRect;
  scale: number;
  showDims: boolean;
  live: boolean;
  swapHint: boolean;
}) {
  const wPx = rect.w * scale;
  const hPx = rect.h * scale;
  if (wPx < 34 || hPx < 22) return null;
  const name = swapHint ? `⇄ swap with ${room.name}` : room.name.toUpperCase();
  // Shrink the font until the name fits the room (uppercase + tracking
  // runs about 0.74 em per character).
  let fs = 12;
  while (fs > 8 && name.length * fs * 0.74 + 12 > wPx - 6) fs -= 0.5;
  const dims = `${ftToFtIn(rect.w)} × ${ftToFtIn(rect.h)}`;
  const showD = (showDims || live) && hPx > 38;
  const boxW = Math.min(wPx - 6, Math.max(name.length * fs * 0.74, showD ? dims.length * 5.8 : 0) + 12);
  const boxH = showD ? fs + 16 : fs + 6;
  const cx = (rect.x + rect.w / 2) * scale;
  const cy = (rect.y + rect.h / 2) * scale;
  return (
    <Group listening={false} x={cx - boxW / 2} y={cy - boxH / 2}>
      <Rect width={boxW} height={boxH} fill={live ? '#0f766e' : 'rgba(255,255,255,0.86)'} cornerRadius={4} />
      <Text
        width={boxW}
        y={3}
        align="center"
        text={name}
        fontSize={fs}
        fontStyle="700"
        letterSpacing={0.4}
        fill={live ? '#ffffff' : '#1c1917'}
        wrap="none"
        ellipsis
      />
      {showD && (
        <Text
          width={boxW}
          y={fs + 5}
          align="center"
          text={live ? `${dims} · ${sqFt(rect.w * rect.h)}` : dims}
          fontSize={9.5}
          fill={live ? '#ccfbf1' : '#57534e'}
          wrap="none"
          ellipsis
        />
      )}
    </Group>
  );
}

function DimLine({
  x1, y1, x2, y2, label, vertical,
}: { x1: number; y1: number; x2: number; y2: number; label: string; vertical?: boolean }) {
  const t = 5;
  return (
    <Group listening={false}>
      <Line points={[x1, y1, x2, y2]} stroke="#57534e" strokeWidth={1} />
      {vertical ? (
        <>
          <Line points={[x1 - t, y1 - t, x1 + t, y1 + t]} stroke="#57534e" strokeWidth={1} />
          <Line points={[x2 - t, y2 - t, x2 + t, y2 + t]} stroke="#57534e" strokeWidth={1} />
          <Text x={x1 + 6} y={(y1 + y2) / 2 + 20} rotation={-90} text={label} fontSize={11} fontStyle="600" fill="#44403c" />
        </>
      ) : (
        <>
          <Line points={[x1 - t, y1 + t, x1 + t, y1 - t]} stroke="#57534e" strokeWidth={1} />
          <Line points={[x2 - t, y2 + t, x2 + t, y2 - t]} stroke="#57534e" strokeWidth={1} />
          <Text x={x1} y={y1 + 4} width={x2 - x1} align="center" text={label} fontSize={11} fontStyle="600" fill="#44403c" />
        </>
      )}
    </Group>
  );
}

// unused helper kept for parity with older callers
export function rectArea(r: { w: number; h: number }) {
  return r.w * r.h;
}

void catalogueItem;
void Circle;

// Phase 8: ghost-render the proposed rooms on top of the current plan.
// Modified/added rooms are stroked in teal and hatched; removed rooms
// get a red outline on their old location.
function DiffOverlay({
  scale,
  diff,
}: {
  scale: number;
  diff: import('@/types/api').PlanDiffSummary;
}) {
  return (
    <>
      {diff.rooms.map((r) => {
        if (r.change === 'unchanged') return null;
        if (r.change === 'removed' && r.before) {
          const { x1, y1, x2, y2 } = r.before;
          return (
            <Group key={`d-${r.id}`} listening={false}>
              <Rect
                x={x1 * scale}
                y={y1 * scale}
                width={(x2 - x1) * scale}
                height={(y2 - y1) * scale}
                stroke="#dc2626"
                strokeWidth={2}
                dash={[6, 4]}
                fill="rgba(220,38,38,0.08)"
              />
              <Text
                x={x1 * scale + 3}
                y={y1 * scale + 3}
                text={`− ${r.before.name}`}
                fontSize={10}
                fontStyle="600"
                fill="#b91c1c"
              />
            </Group>
          );
        }
        if (r.after) {
          const { x1, y1, x2, y2 } = r.after;
          const isAdded = r.change === 'added';
          return (
            <Group key={`d-${r.id}`} listening={false}>
              <Rect
                x={x1 * scale}
                y={y1 * scale}
                width={(x2 - x1) * scale}
                height={(y2 - y1) * scale}
                stroke="#0f766e"
                strokeWidth={2.5}
                dash={[6, 3]}
                fill={isAdded ? 'rgba(15,118,110,0.18)' : 'rgba(15,118,110,0.08)'}
              />
              <Text
                x={x1 * scale + 3}
                y={y1 * scale + 3}
                text={`${isAdded ? '+' : '~'} ${r.after.name}`}
                fontSize={10}
                fontStyle="600"
                fill="#0f766e"
              />
            </Group>
          );
        }
        return null;
      })}
    </>
  );
}

function GridLines({
  widthFt,
  depthFt,
  step,
  scale,
}: {
  widthFt: number;
  depthFt: number;
  step: number;
  scale: number;
}) {
  const xs: number[] = [];
  for (let x = step; x < widthFt; x += step) xs.push(x);
  const ys: number[] = [];
  for (let y = step; y < depthFt; y += step) ys.push(y);
  return (
    <>
      {xs.map((x) => (
        <Line
          key={`vx-${x}`}
          points={[x * scale, 0, x * scale, depthFt * scale]}
          stroke="#e5e7eb"
          strokeWidth={0.5}
          listening={false}
        />
      ))}
      {ys.map((y) => (
        <Line
          key={`hy-${y}`}
          points={[0, y * scale, widthFt * scale, y * scale]}
          stroke="#e5e7eb"
          strokeWidth={0.5}
          listening={false}
        />
      ))}
    </>
  );
}

function EdgeHandle({
  edge,
  rect,
  onStart,
  onMove,
  onEnd,
}: {
  edge: EdgeName;
  rect: { x: number; y: number; w: number; h: number };
  onStart: () => void;
  onMove: (absPx: { x: number; y: number }) => void;
  onEnd: () => void;
}) {
  const ref = useRef<Konva.Rect | null>(null);
  const vertical = edge === 'left' || edge === 'right';
  const w = vertical ? 9 : 30;
  const h = vertical ? 30 : 9;
  let cx = rect.x + rect.w / 2;
  let cy = rect.y + rect.h / 2;
  if (edge === 'left') cx = rect.x;
  if (edge === 'right') cx = rect.x + rect.w;
  if (edge === 'top') cy = rect.y;
  if (edge === 'bottom') cy = rect.y + rect.h;
  const cursor = vertical ? 'ew-resize' : 'ns-resize';
  return (
    <Rect
      ref={ref}
      x={cx - w / 2}
      y={cy - h / 2}
      width={w}
      height={h}
      fill="#0f766e"
      stroke="#ffffff"
      strokeWidth={2}
      cornerRadius={5}
      shadowColor="#000"
      shadowBlur={4}
      shadowOpacity={0.25}
      hitStrokeWidth={HANDLE}
      draggable
      onMouseEnter={(e) => (e.target.getStage()!.container().style.cursor = cursor)}
      onMouseLeave={(e) => (e.target.getStage()!.container().style.cursor = 'default')}
      onMouseDown={(e) => {
        e.cancelBubble = true;
      }}
      onDragStart={(e) => {
        e.cancelBubble = true;
        onStart();
      }}
      dragBoundFunc={(pos) => {
        onMove({ x: pos.x + w / 2, y: pos.y + h / 2 });
        const abs = ref.current?.getAbsolutePosition() ?? pos;
        return vertical ? { x: pos.x, y: abs.y } : { x: abs.x, y: pos.y };
      }}
      onDragEnd={(e) => {
        e.cancelBubble = true;
        onEnd();
      }}
    />
  );
}

function NorthArrow({ x, y }: { x: number; y: number }) {
  return (
    <Group x={x} y={y} listening={false}>
      <Circle radius={14} stroke="#4b5563" strokeWidth={1} fill="#fff" />
      <Line points={[0, -10, 0, 10]} stroke="#4b5563" strokeWidth={1} />
      <Line points={[0, -10, -4, 0, 0, -2, 4, 0, 0, -10]} fill="#1f2937" stroke="#1f2937" closed />
      <Text x={-4} y={-22} text="N" fontSize={11} fill="#1f2937" />
    </Group>
  );
}

export type { Plan };

/** Dashed measuring line with a distance tag, in plan-group coordinates. */
function MeasureOverlay({ pts, scale }: { pts: Array<{ x: number; y: number }>; scale: number }) {
  if (pts.length === 0) return null;
  const [a, b] = pts;
  const dot = (p: { x: number; y: number }, k: string) => (
    <Circle key={k} x={p.x * scale} y={p.y * scale} radius={4} fill="#ea580c" stroke="#fff" strokeWidth={1.5} listening={false} />
  );
  if (!b) return <Group listening={false}>{dot(a, 'a')}</Group>;
  const dist = Math.hypot(b.x - a.x, b.y - a.y);
  const mx = ((a.x + b.x) / 2) * scale;
  const my = ((a.y + b.y) / 2) * scale;
  const label = ftToFtIn(dist);
  const w = Math.max(56, label.length * 7.5 + 14);
  return (
    <Group listening={false}>
      <Line points={[a.x * scale, a.y * scale, b.x * scale, b.y * scale]} stroke="#ea580c" strokeWidth={2} dash={[7, 5]} />
      {dot(a, 'a')}
      {dot(b, 'b')}
      <Rect x={mx - w / 2} y={my - 11} width={w} height={22} cornerRadius={5} fill="#ea580c" />
      <Text x={mx - w / 2} y={my - 6} width={w} align="center" text={label} fontSize={12} fontStyle="bold" fill="#fff" />
    </Group>
  );
}
