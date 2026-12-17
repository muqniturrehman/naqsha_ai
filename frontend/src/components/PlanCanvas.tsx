// Interactive plan editor built on react-konva.
//
// ONE interface, no modes (CLAUDE.md): clicking + dragging is the "simple"
// path; precise typed values live in the right Inspector on the same screen.
//
// Interactions provided here:
//   - Click a room, wall, or opening to select it (writes store.editor.selection).
//   - Drag a room to move; snap-to-grid + snap-to-neighbours + plot clamp.
//   - Drag an edge handle to resize from that side.
//   - Dimension labels follow the pointer while dragging.
//   - Delete key and undo/redo come from useKeybindings().
//   - Room palette drops create new rooms (handled here via onDrop on the
//     wrapping div, not in Konva — HTML drag-and-drop works directly).
//
// Walls regenerate server-side on commit via useLiveCheck. During a drag we
// hide walls and openings on the moving room so the cursor stays snappy.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Arc, Circle, Group, Layer, Line, Rect, Stage, Text } from 'react-konva';
import type Konva from 'konva';
import { useStore } from '@/state/store';
import type { Plan, RoomType } from '@/types/plan';
import { roomColor } from '@/lib/roomColors';
import { ftToFtIn, sqFt } from '@/lib/format';
import {
  addRoom,
  defaultRoomName,
  getRoomRect,
  snapMoveRect,
  snapResizeRect,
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
} from '@/lib/geometry';
import { PendingEditBanner } from './editor/PendingEditBanner';

const PAD = 40;
const HANDLE_SIZE = 10;  // in screen pixels
type EdgeName = 'left' | 'right' | 'top' | 'bottom';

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

  // Live drag/resize state (not in the store — would thrash subscribers).
  const [drag, setDrag] = useState<{
    roomId: string;
    rect: { x: number; y: number; w: number; h: number };
    edge?: EdgeName;
  } | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Rooms that have a failing finding against them (for red/amber outlines).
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

  const scale = useMemo(
    () => fitScale(plot, { x: 0, y: 0, w: size.w, h: size.h }, PAD),
    [plot, size],
  );
  const offsetX = (size.w - plot.width_ft * scale) / 2;
  const offsetY = (size.h - plot.depth_ft * scale) / 2;

  const toFt = (xPx: number, yPx: number) => ({
    x: (xPx - offsetX) / scale,
    y: (yPx - offsetY) / scale,
  });

  // Drop a new room from the palette.
  function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    if (!plan || readOnly) return;
    const type = e.dataTransfer.getData('application/x-room-type') as RoomType;
    if (!type) return;
    const bounds = containerRef.current?.getBoundingClientRect();
    if (!bounds) return;
    const pt = toFt(e.clientX - bounds.left, e.clientY - bounds.top);
    const W = 10;
    const H = 10;
    const rect = { x: pt.x - W / 2, y: pt.y - H / 2, w: W, h: H };
    const ctx = {
      plot,
      rooms: planRooms(plan).map((r) => ({ id: r.id, rect: roomBounds(r.polygon.outer) })),
      gridFt: snapEnabled ? gridFt : 0,
    };
    const snapped = snapMoveRect(ctx, rect);
    const next = addRoom(plan, type, snapped, defaultRoomName(type));
    const newRoom = planRooms(next).at(-1);
    commit(next);
    if (newRoom) select({ kind: 'room', id: newRoom.id });
  }

  const rs = plan ? planRooms(plan) : [];
  const ws = plan ? walls(plan) : [];
  const os = plan ? openings(plan) : [];

  function onStageMouseDown(e: Konva.KonvaEventObject<MouseEvent>) {
    // Click on empty canvas = deselect.
    if (e.target === e.target.getStage()) select(null);
  }

  function startRoomDrag(roomId: string) {
    if (!plan) return;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return;
    setDrag({ roomId, rect });
    select({ kind: 'room', id: roomId });
  }

  function duringRoomDrag(roomId: string, posPx: { x: number; y: number }) {
    if (!plan) return;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return;
    const ft = toFt(posPx.x, posPx.y);
    const next = { x: ft.x, y: ft.y, w: rect.w, h: rect.h };
    const ctx = {
      plot,
      rooms: rs.map((r) => ({ id: r.id, rect: roomBounds(r.polygon.outer) })),
      gridFt: snapEnabled ? gridFt : 0,
      excludeId: roomId,
    };
    const snapped = snapMoveRect(ctx, next);
    setDrag({ roomId, rect: snapped });
    return snapped;
  }

  function endRoomDrag(roomId: string) {
    if (drag && plan) {
      commit(updateRoomRect(plan, roomId, drag.rect));
    }
    setDrag(null);
  }

  function startEdgeDrag(roomId: string, edge: EdgeName) {
    if (!plan) return;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return;
    setDrag({ roomId, rect, edge });
    select({ kind: 'room', id: roomId });
  }

  function duringEdgeDrag(roomId: string, edge: EdgeName, posPx: { x: number; y: number }) {
    if (!plan) return;
    const rect = getRoomRect(plan, roomId);
    if (!rect) return;
    const ft = toFt(posPx.x, posPx.y);
    const ctx = {
      plot,
      rooms: rs.map((r) => ({ id: r.id, rect: roomBounds(r.polygon.outer) })),
      gridFt: snapEnabled ? gridFt : 0,
      excludeId: roomId,
    };
    const next = snapResizeRect(ctx, rect, edge, ft);
    setDrag({ roomId, rect: next, edge });
  }

  function endEdgeDrag(roomId: string) {
    if (drag && plan) commit(updateRoomRect(plan, roomId, drag.rect));
    setDrag(null);
  }

  // Helper: visible rect for a room (override with drag state if dragging).
  const rectFor = (roomId: string) =>
    drag?.roomId === roomId ? drag.rect : roomBounds(rs.find((r) => r.id === roomId)!.polygon.outer);

  return (
    <div
      ref={containerRef}
      onDragOver={(e) => e.preventDefault()}
      onDrop={onDrop}
      className="relative h-full w-full bg-[radial-gradient(circle_at_center,#fff_0%,#f3f4f6_100%)]"
    >
      {!plan && (
        <div className="absolute inset-0 flex items-center justify-center text-sm text-ink-muted">
          No plan yet — write a brief, pick a library plan, or drag a room from the palette.
        </div>
      )}
      {plan && (
        <Stage width={size.w} height={size.h} onMouseDown={onStageMouseDown}>
          <Layer>
            <Group x={offsetX} y={offsetY}>
              {view.grid && (
                <GridLines
                  widthFt={plot.width_ft}
                  depthFt={plot.depth_ft}
                  step={gridFt * 2}
                  scale={scale}
                />
              )}

              {/* Plot boundary */}
              <Rect
                x={0}
                y={0}
                width={plot.width_ft * scale}
                height={plot.depth_ft * scale}
                stroke="#1f2937"
                strokeWidth={2}
                dash={[6, 4]}
                listening={false}
              />

              <Text
                x={0}
                y={-18}
                width={plot.width_ft * scale}
                align="center"
                fontSize={11}
                fill="#6b7280"
                text={`Road · facing ${plot.facing}`}
                listening={false}
              />

              {/* Rooms */}
              {rs.map((r) => {
                const rect = rectFor(r.id);
                const col = roomColor(r.type);
                const isSelected = selection?.kind === 'room' && selection.id === r.id;
                const isHighlighted = affected?.room_ids?.includes(r.id);
                const failKind = failingRoomIds.get(r.id);
                const outline = isSelected
                  ? '#0f766e'
                  : isHighlighted
                    ? '#0f766e'
                    : failKind === 'legal'
                      ? '#dc2626'
                      : failKind === 'advice'
                        ? '#d97706'
                        : col.border;
                const strokeW = isHighlighted ? 4 : isSelected || failKind ? 2.5 : 1;
                const dimmed = hasHighlight && !isHighlighted;
                return (
                  <Group
                    key={r.id}
                    draggable={!readOnly}
                    opacity={dimmed ? 0.35 : 1}
                    x={rect.x * scale}
                    y={rect.y * scale}
                    onMouseDown={(e) => {
                      e.cancelBubble = true;
                      if (!readOnly) select({ kind: 'room', id: r.id });
                    }}
                    onDragStart={() => startRoomDrag(r.id)}
                    dragBoundFunc={(pos) => {
                      const snapped = duringRoomDrag(r.id, { x: pos.x, y: pos.y });
                      return snapped
                        ? { x: snapped.x * scale, y: snapped.y * scale }
                        : pos;
                    }}
                    onDragEnd={() => endRoomDrag(r.id)}
                  >
                    <Rect
                      x={0}
                      y={0}
                      width={rect.w * scale}
                      height={rect.h * scale}
                      fill={col.fill}
                      stroke={isHighlighted ? '#e11d48' : outline}
                      strokeWidth={strokeW}
                      opacity={0.9}
                      cornerRadius={2}
                      shadowColor={isHighlighted ? '#e11d48' : undefined}
                      shadowBlur={isHighlighted ? 18 : 0}
                      shadowOpacity={isHighlighted ? 0.55 : 0}
                    />
                    {view.labels && rect.w * scale > 40 && rect.h * scale > 24 && (
                      <>
                        <Text
                          x={4}
                          y={4}
                          width={Math.max(10, rect.w * scale - 8)}
                          fontSize={11}
                          fontStyle="600"
                          fill="#1f2937"
                          text={r.name}
                          listening={false}
                        />
                        {view.dimensions && rect.w * scale > 70 && rect.h * scale > 32 && (
                          <Text
                            x={4}
                            y={18}
                            width={Math.max(10, rect.w * scale - 8)}
                            fontSize={9}
                            fill="#6b7280"
                            text={`${ftToFtIn(rect.w)} × ${ftToFtIn(rect.h)} · ${sqFt(rectArea(rect))}`}
                            listening={false}
                          />
                        )}
                      </>
                    )}

                    {/* Edge handles, shown only when the room is selected */}
                    {isSelected &&
                      !readOnly &&
                      (['left', 'right', 'top', 'bottom'] as const).map((edge) => (
                        <EdgeHandle
                          key={edge}
                          edge={edge}
                          rect={{ x: 0, y: 0, w: rect.w * scale, h: rect.h * scale }}
                          onStart={() => startEdgeDrag(r.id, edge)}
                          onMove={(posPx) =>
                            duringEdgeDrag(r.id, edge, {
                              x: posPx.x + rect.x * scale,
                              y: posPx.y + rect.y * scale,
                            })
                          }
                          onEnd={() => endEdgeDrag(r.id)}
                        />
                      ))}
                  </Group>
                );
              })}

              {/* Walls — hide the ones belonging to the moving room */}
              {!drag &&
                ws.map((w) => (
                  <Line
                    key={w.id}
                    points={[w.a.x * scale, w.a.y * scale, w.b.x * scale, w.b.y * scale]}
                    stroke={w.exterior ? '#111827' : '#4b5563'}
                    strokeWidth={w.exterior ? 3 : 1.5}
                    lineCap="round"
                    listening={false}
                  />
                ))}

              {/* Openings */}
              {!drag &&
                os.map((o) => {
                  const w = ws.find((x) => x.id === o.wall_id);
                  if (!w) return null;
                  const mid = openingCentre(w, o.offset_ft, o.width_ft);
                  const angle = wallAngleDeg(w);
                  const widthPx = o.width_ft * scale;
                  const isSel = selection?.kind === 'opening' && selection.id === o.id;
                  const strokeC = isSel
                    ? '#0f766e'
                    : o.kind === 'door'
                      ? '#0f766e'
                      : o.kind === 'window'
                        ? '#0369a1'
                        : '#6366f1';
                  return (
                    <Group
                      key={o.id}
                      x={mid.x * scale}
                      y={mid.y * scale}
                      rotation={angle}
                      onMouseDown={(e) => {
                        e.cancelBubble = true;
                        select({ kind: 'opening', id: o.id });
                      }}
                    >
                      <Line points={[-widthPx / 2, 0, widthPx / 2, 0]} stroke="#fff" strokeWidth={4} />
                      <Line
                        points={[-widthPx / 2, 0, widthPx / 2, 0]}
                        stroke={strokeC}
                        strokeWidth={isSel ? 2.5 : 1.5}
                        dash={o.kind === 'ventilator' ? [2, 2] : undefined}
                      />
                      {o.kind === 'door' && (
                        <Arc
                          x={-widthPx / 2}
                          y={0}
                          innerRadius={0}
                          outerRadius={widthPx}
                          angle={90}
                          stroke={strokeC}
                          strokeWidth={1}
                          dash={[2, 2]}
                        />
                      )}
                    </Group>
                  );
                })}

              {/* Phase 8: pending-edit diff overlay */}
              {pending && (
                <DiffOverlay
                  scale={scale}
                  diff={pending.diff}
                />
              )}

              <NorthArrow x={plot.width_ft * scale - 24} y={plot.depth_ft * scale - 36} />
            </Group>
          </Layer>
        </Stage>
      )}

      <Legend />
      <PendingEditBanner />
    </div>
  );
}

function rectArea(r: { w: number; h: number }) {
  return r.w * r.h;
}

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
  onMove: (posPx: { x: number; y: number }) => void;
  onEnd: () => void;
}) {
  const half = HANDLE_SIZE / 2;
  // Position the handle at the edge midpoint.
  let x = 0;
  let y = 0;
  let cursor = 'nwse-resize';
  if (edge === 'left') {
    x = -half;
    y = rect.h / 2 - half;
    cursor = 'ew-resize';
  } else if (edge === 'right') {
    x = rect.w - half;
    y = rect.h / 2 - half;
    cursor = 'ew-resize';
  } else if (edge === 'top') {
    x = rect.w / 2 - half;
    y = -half;
    cursor = 'ns-resize';
  } else {
    x = rect.w / 2 - half;
    y = rect.h - half;
    cursor = 'ns-resize';
  }
  return (
    <Rect
      x={x}
      y={y}
      width={HANDLE_SIZE}
      height={HANDLE_SIZE}
      fill="#ffffff"
      stroke="#0f766e"
      strokeWidth={1.5}
      cornerRadius={2}
      draggable
      onMouseEnter={(e) => (e.target.getStage()!.container().style.cursor = cursor)}
      onMouseLeave={(e) => (e.target.getStage()!.container().style.cursor = 'default')}
      onDragStart={(e) => {
        e.cancelBubble = true;
        onStart();
      }}
      dragBoundFunc={(pos) => {
        onMove({ x: pos.x + half, y: pos.y + half });
        return { x, y }; // keep handle visually at edge; actual rect updates separately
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

function Legend() {
  const types = [
    'bedroom',
    'master_bedroom',
    'bathroom',
    'kitchen',
    'drawing_room',
    'tv_lounge',
    'car_porch',
    'lobby',
    'open_courtyard',
  ];
  return (
    <div className="absolute bottom-3 left-3 flex flex-wrap items-center gap-1 rounded-md border border-line bg-surface/80 px-2 py-1 text-[10px] text-ink-soft">
      {types.map((t) => {
        const c = roomColor(t);
        return (
          <span key={t} className="flex items-center gap-1 pr-2">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ background: c.fill, border: `1px solid ${c.border}` }}
            />
            {t.replace('_', ' ')}
          </span>
        );
      })}
    </div>
  );
}

export type { Plan };
