// 3D view of the current plan.
//
// Walls are built from the same plan JSON the 2D editor uses; selecting a
// room in 2D (or clicking a compliance finding) highlights it here. Floors
// get a procedural material by room type, rooms get approximate furniture
// blocks, and "Fly around" animates the camera around the house.
//
// No network: the old drei <Environment preset> pulled an HDR from a CDN,
// which breaks an offline demo, so lighting is now lights-only.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Html, OrbitControls } from '@react-three/drei';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import { Armchair, Eye, Footprints, Layers3, Orbit, Pause, Plane, Tag } from 'lucide-react';
import { useStore } from '@/state/store';
import { buildScene, DEFAULT_WALL_HEIGHT_FT, type SceneData } from '@/lib/scene3d';
import { FLOOR_BY_ROOM, FLOOR_LABEL, floorTexture, type FloorKind } from '@/lib/floorTextures';

type CameraMode = 'orbit' | 'cutaway' | 'street';

const CUTAWAY_HEIGHT_FT = 4;

export function Scene3D({ autoFly = false }: { autoFly?: boolean } = {}) {
  const plan = useStore((s) => s.plan);
  const selection = useStore((s) => s.editor.selection);
  const select = useStore((s) => s.select);
  const readOnly = useStore((s) => s.ui.readOnly);
  const affected = useStore((s) => s.highlightedAffected);
  const [mode, setMode] = useState<CameraMode>('orbit');
  const [wallHeightFt, setWallHeightFt] = useState(DEFAULT_WALL_HEIGHT_FT);
  const [showFurniture, setShowFurniture] = useState(true);
  const [showLabels, setShowLabels] = useState(true);
  const [fly, setFly] = useState(autoFly);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const scene: SceneData | null = useMemo(
    () => (plan ? buildScene(plan, wallHeightFt) : null),
    [plan, wallHeightFt],
  );

  // Register a way to grab the canvas's PNG for PDF export.
  useEffect(() => {
    if (!canvasRef.current) return;
    const el = canvasRef.current;
    const grab = () => {
      try {
        return el.toDataURL('image/png');
      } catch {
        return null;
      }
    };
    (window as unknown as { __naqshaSnapshot?: () => string | null }).__naqshaSnapshot = grab;
    return () => {
      delete (window as unknown as { __naqshaSnapshot?: unknown }).__naqshaSnapshot;
    };
  }, [scene]);

  if (!plan || !scene) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-ink-muted">
        Generate or load a plan to see the 3D view.
      </div>
    );
  }

  const selectedRoomId = selection?.kind === 'room' ? selection.id : null;
  const highlightIds = new Set(affected?.room_ids ?? []);
  const floorsUsed = Array.from(
    new Set(scene.slabs.map((s) => FLOOR_BY_ROOM[s.type]).filter(Boolean)),
  ) as FloorKind[];

  return (
    <div className="relative h-full w-full">
      <Canvas
        shadows
        dpr={[1, 1.5]}
        gl={{ preserveDrawingBuffer: true }}   // for toDataURL
        onCreated={({ gl }) => {
          canvasRef.current = gl.domElement;
        }}
        camera={{ ...cameraFor('orbit', scene), near: 0.5, far: 1000 }}
      >
        <color attach="background" args={['#eef2f1']} />
        <fog attach="fog" args={['#eef2f1', 140, 320]} />
        <ambientLight intensity={0.55} />
        <hemisphereLight args={['#f0fdfa', '#d6d3d1', 0.7]} />
        <directionalLight
          position={[scene.plotWidthFt * 0.9, 60, -scene.plotDepthFt * 0.35]}
          intensity={1.5}
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-45}
          shadow-camera-right={45}
          shadow-camera-top={45}
          shadow-camera-bottom={-45}
          shadow-bias={-0.0005}
        />

        <SceneGroup
          scene={scene}
          selectedRoomId={selectedRoomId}
          highlightIds={highlightIds}
          mode={mode}
          onPickRoom={(id) => !readOnly && select({ kind: 'room', id })}
          showFurniture={showFurniture}
          showLabels={showLabels}
          wallHeightFt={wallHeightFt}
        />

        <OrbitControls
          makeDefault
          enablePan
          enableZoom
          enableRotate={mode !== 'street'}
          minDistance={8}
          maxDistance={300}
          maxPolarAngle={Math.PI / 2.05}
          onStart={() => setFly(false)}
        />
        <CameraRig mode={mode} scene={scene} />
        <FlyAround active={fly} scene={scene} />
      </Canvas>

      {/* Camera controls */}
      <div className="absolute left-3 top-3 z-10 flex flex-col gap-1 rounded-xl border border-line bg-white/90 p-1.5 text-[11px] shadow-sm backdrop-blur">
        <div className="label px-1">Camera</div>
        {(
          [
            ['orbit', 'Orbit', Orbit],
            ['cutaway', 'Cutaway', Layers3],
            ['street', 'Street', Footprints],
          ] as const
        ).map(([m, label, Icon]) => (
          <button
            key={m}
            className={`flex items-center gap-1.5 rounded-lg px-2 py-1 text-left hover:bg-surface-hover ${
              mode === m ? 'bg-brand-50 font-medium text-brand' : ''
            }`}
            onClick={() => {
              setFly(false);
              setMode(m);
            }}
          >
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
        <button
          data-testid="fly-around"
          className={`mt-1 flex items-center gap-1.5 rounded-lg px-2 py-1.5 font-medium ${
            fly ? 'bg-brand text-white' : 'bg-brand-50 text-brand hover:bg-brand-soft/40'
          }`}
          onClick={() => {
            if (mode === 'street') setMode('orbit');
            setFly((v) => !v);
          }}
        >
          {fly ? <Pause className="h-3.5 w-3.5" /> : <Plane className="h-3.5 w-3.5" />}
          {fly ? 'Stop' : 'Fly around'}
        </button>
      </div>

      <div className="absolute right-3 top-3 z-10 flex flex-col gap-1.5 rounded-xl border border-line bg-white/90 p-2 text-[11px] shadow-sm backdrop-blur">
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={showFurniture} onChange={(e) => setShowFurniture(e.target.checked)} />
          <Armchair className="h-3.5 w-3.5 text-ink-soft" /> Furniture
        </label>
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={showLabels} onChange={(e) => setShowLabels(e.target.checked)} />
          <Tag className="h-3.5 w-3.5 text-ink-soft" /> Labels
        </label>
        <label className="flex items-center gap-1.5">
          <Eye className="h-3.5 w-3.5 text-ink-soft" /> Walls
          <input
            type="number"
            min={7}
            max={14}
            step={0.5}
            value={wallHeightFt}
            onChange={(e) => setWallHeightFt(parseFloat(e.target.value) || DEFAULT_WALL_HEIGHT_FT)}
            className="w-12 rounded border border-line px-1 py-0.5 text-right"
          />
          ft
        </label>
      </div>

      {/* Floor legend */}
      <div className="absolute bottom-10 left-3 z-10 rounded-xl border border-line bg-white/90 p-2 text-[10px] shadow-sm backdrop-blur">
        <div className="label mb-1">Floors</div>
        <div className="grid grid-cols-2 gap-x-3 gap-y-1">
          {floorsUsed.map((k) => (
            <span key={k} className="flex items-center gap-1.5 text-ink-soft">
              <span className={`floor-swatch floor-${k}`} /> {FLOOR_LABEL[k]}
            </span>
          ))}
        </div>
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 text-[10px] text-ink-muted">
        Approximate massing, furniture and finishes — visual aid only.
      </div>
    </div>
  );
}

function cameraFor(mode: CameraMode, scene: SceneData) {
  const w = scene.plotWidthFt;
  const d = scene.plotDepthFt;
  if (mode === 'street') {
    return { position: [w / 2, 5.5, -22] as [number, number, number], fov: 55, target: [w / 2, 5, d / 3] as [number, number, number] };
  }
  if (mode === 'cutaway') {
    return { position: [w * 0.5, d * 1.45, d * 1.25] as [number, number, number], fov: 42, target: [w / 2, 0, d / 2] as [number, number, number] };
  }
  return {
    position: [w * 1.6, d * 1.55, -d * 0.6] as [number, number, number],
    fov: 40,
    target: [w / 2, 0, d / 2] as [number, number, number],
  };
}

/** Moves the camera when the mode changes (Canvas's camera prop is initial-only). */
function CameraRig({ mode, scene }: { mode: CameraMode; scene: SceneData }) {
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as OrbitControlsImpl | null;
  useEffect(() => {
    const c = cameraFor(mode, scene);
    camera.position.set(...c.position);
    if ('fov' in camera) {
      (camera as THREE_PerspectiveCamera).fov = c.fov;
      camera.updateProjectionMatrix();
    }
    if (controls) {
      controls.target.set(...c.target);
      controls.update();
    } else {
      camera.lookAt(...c.target);
    }
    // Only re-frame when the mode or plot size changes, not on every edit
    // (that would yank the camera while the user is working).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, scene.plotWidthFt, scene.plotDepthFt, camera, controls]);
  return null;
}
type THREE_PerspectiveCamera = import('three').PerspectiveCamera;

/** Slow cinematic orbit: radius and height breathe so it feels like a fly-by. */
function FlyAround({ active, scene }: { active: boolean; scene: SceneData }) {
  const camera = useThree((s) => s.camera);
  const controls = useThree((s) => s.controls) as OrbitControlsImpl | null;
  const t = useRef(0);
  const a0 = useRef(0);
  const cx = scene.plotWidthFt / 2;
  const cz = scene.plotDepthFt / 2;
  useEffect(() => {
    if (active) {
      t.current = 0;
      a0.current = Math.atan2(camera.position.z - cz, camera.position.x - cx);
    }
  }, [active, camera, cx, cz]);
  useFrame((_, dt) => {
    if (!active) return;
    t.current += Math.min(dt, 0.05);
    const T = t.current;
    const R = Math.max(scene.plotWidthFt, scene.plotDepthFt) * (1.35 + 0.2 * Math.sin(T * 0.45));
    const H = 42 + 22 * (0.5 + 0.5 * Math.sin(T * 0.3 + 1));
    const a = a0.current + T * 0.32;
    camera.position.set(cx + R * Math.cos(a), H, cz + R * Math.sin(a));
    if (controls) {
      controls.target.set(cx, 2, cz);
      controls.update();
    } else camera.lookAt(cx, 2, cz);
  });
  return null;
}

function SceneGroup({
  scene,
  selectedRoomId,
  highlightIds,
  mode,
  onPickRoom,
  showFurniture,
  showLabels,
  wallHeightFt,
}: {
  scene: SceneData;
  selectedRoomId: string | null;
  highlightIds: Set<string>;
  mode: CameraMode;
  onPickRoom: (id: string) => void;
  showFurniture: boolean;
  showLabels: boolean;
  wallHeightFt: number;
}) {
  // In cutaway mode we clip the walls above 4 ft.
  const wallMaxTopFt = mode === 'cutaway' ? CUTAWAY_HEIGHT_FT : wallHeightFt;
  const W = scene.plotWidthFt;
  const D = scene.plotDepthFt;

  return (
    <group>
      {/* Ground around the plot */}
      <mesh receiveShadow position={[W / 2, -0.06, D / 2]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[W + 120, D + 120]} />
        <meshStandardMaterial color="#d9dccf" roughness={1} />
      </mesh>
      {/* Road in front (y = 0 is the road side) */}
      <mesh receiveShadow position={[W / 2, -0.04, -9]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[W + 120, 14]} />
        <meshStandardMaterial color="#4b5563" roughness={0.95} />
      </mesh>
      {Array.from({ length: 14 }, (_, i) => (
        <mesh key={i} position={[W / 2 - 52 + i * 8, -0.03, -9]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[4, 0.35]} />
          <meshBasicMaterial color="#f8fafc" />
        </mesh>
      ))}

      <PlotEdge w={W} d={D} />

      {/* Floors with materials */}
      {scene.slabs.map((s) => (
        <FloorSlab
          key={`slab-${s.roomId}`}
          slab={s}
          selected={s.roomId === selectedRoomId}
          highlighted={highlightIds.has(s.roomId)}
          onPick={() => onPickRoom(s.roomId)}
        />
      ))}

      {/* Walls, clipped by mode */}
      {scene.walls.map((w, i) => {
        const bottomFt = w.cy - w.sy / 2;
        const topFt = Math.min(w.cy + w.sy / 2, wallMaxTopFt);
        if (topFt - bottomFt < 0.05) return null;
        const newSy = topFt - bottomFt;
        const newCy = (bottomFt + topFt) / 2;
        const selected = w.roomId === selectedRoomId;
        const hi = highlightIds.has(w.roomId);
        return (
          <mesh key={`wall-${w.roomId}-${i}`} position={[w.cx, newCy, w.cz]} castShadow receiveShadow>
            <boxGeometry args={[w.sx, newSy, w.sz]} />
            <meshStandardMaterial
              color={hi ? '#fda4af' : selected ? '#5eead4' : w.exterior ? '#e9e2d4' : '#f7f4ee'}
              roughness={0.92}
              metalness={0.0}
            />
          </mesh>
        );
      })}

      {/* Furniture */}
      {showFurniture &&
        scene.furniture.map((f, i) => (
          <mesh key={`furn-${i}`} position={[f.cx, f.cz, f.cy]} castShadow receiveShadow>
            {f.shape === 'sphere' ? (
              <sphereGeometry args={[f.sx / 2, 16, 12]} />
            ) : f.shape === 'cyl' ? (
              <cylinderGeometry args={[f.sx / 2, f.sx / 2, f.sy, 16]} />
            ) : (
              <boxGeometry args={[f.sx, f.sy, f.sz]} />
            )}
            <meshStandardMaterial
              color={f.color}
              roughness={f.kind === 'tv' || f.kind === 'car' ? 0.3 : 0.75}
              metalness={f.kind === 'car' ? 0.4 : 0}
              transparent={f.kind === 'car_cabin'}
              opacity={f.kind === 'car_cabin' ? 0.75 : 1}
            />
          </mesh>
        ))}

      {/* Room labels */}
      {showLabels &&
        scene.slabs.map((s) => (
          <Html key={`lbl-${s.roomId}`} position={[s.cx, 0.6, s.cy]} center zIndexRange={[5, 0]}>
            <div
              className={`pointer-events-none whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-medium shadow-sm ${
                highlightIds.has(s.roomId) ? 'bg-rose-600 text-white' : 'bg-white/85 text-ink'
              }`}
            >
              {s.name}
            </div>
          </Html>
        ))}
    </group>
  );
}

function FloorSlab({
  slab,
  selected,
  highlighted,
  onPick,
}: {
  slab: SceneData['slabs'][number];
  selected: boolean;
  highlighted: boolean;
  onPick: () => void;
}) {
  const kind = FLOOR_BY_ROOM[slab.type];
  const map = useMemo(() => (kind ? floorTexture(kind, slab.sx, slab.sz) : null), [kind, slab.sx, slab.sz]);
  useEffect(() => () => map?.dispose(), [map]);
  return (
    <mesh
      position={[slab.cx, 0.03, slab.cy]}
      rotation={[-Math.PI / 2, 0, 0]}
      receiveShadow
      onClick={(e) => {
        e.stopPropagation();
        onPick();
      }}
    >
      <planeGeometry args={[slab.sx, slab.sz]} />
      <meshStandardMaterial
        map={map ?? undefined}
        color={map ? '#ffffff' : slab.color}
        roughness={kind === 'marble' ? 0.35 : 0.85}
        emissive={highlighted ? '#e11d48' : selected ? '#0f766e' : '#000000'}
        emissiveIntensity={highlighted ? 0.45 : selected ? 0.3 : 0}
      />
    </mesh>
  );
}

function PlotEdge({ w, d }: { w: number; d: number }) {
  // Low boundary wall around the plot.
  const y = 0.6;
  return (
    <group>
      {[
        [0, 0, w, 0],
        [w, 0, w, d],
        [w, d, 0, d],
        [0, d, 0, 0],
      ].map(([x1, z1, x2, z2], i) => (
        <mesh key={i} position={[(x1 + x2) / 2, y / 2, (z1 + z2) / 2]} castShadow receiveShadow>
          <boxGeometry args={[Math.max(0.35, Math.abs(x2 - x1)), y, Math.max(0.35, Math.abs(z2 - z1))]} />
          <meshStandardMaterial color="#a8a29e" roughness={1} />
        </mesh>
      ))}
    </group>
  );
}
