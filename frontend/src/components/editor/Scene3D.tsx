// 3D view of the current plan.
//
// Walls are built from the same plan JSON the 2D editor uses; selecting a
// room in 2D highlights it here. Three camera presets ("orbit",
// "cutaway", "street") share one WebGL canvas so switching between them
// doesn't remount the scene.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Environment } from '@react-three/drei';
import { useStore } from '@/state/store';
import { buildScene, DEFAULT_WALL_HEIGHT_FT, type SceneData } from '@/lib/scene3d';

type CameraMode = 'orbit' | 'cutaway' | 'street';

const CUTAWAY_HEIGHT_FT = 4;

export function Scene3D() {
  const plan = useStore((s) => s.plan);
  const selection = useStore((s) => s.editor.selection);
  const select = useStore((s) => s.select);
  const [mode, setMode] = useState<CameraMode>('orbit');
  const [wallHeightFt, setWallHeightFt] = useState(DEFAULT_WALL_HEIGHT_FT);
  const [showFurniture, setShowFurniture] = useState(true);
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

  const selectedRoomId =
    selection?.kind === 'room' ? selection.id : null;

  return (
    <div className="relative h-full w-full">
      <Canvas
        shadows
        dpr={[1, 1.5]}
        gl={{ preserveDrawingBuffer: true }}   // for toDataURL
        onCreated={({ gl }) => {
          canvasRef.current = gl.domElement;
        }}
        camera={cameraFor(mode, scene)}
      >
        <color attach="background" args={['#f8fafc']} />
        <ambientLight intensity={0.5} />
        <directionalLight
          position={[scene.plotWidthFt * 0.6, 40, scene.plotDepthFt * 0.3]}
          intensity={1.0}
          castShadow
        />
        <hemisphereLight args={['#dbeafe', '#e5e7eb', 0.4]} />

        <SceneGroup
          scene={scene}
          selectedRoomId={selectedRoomId}
          mode={mode}
          onPickRoom={(id) => select({ kind: 'room', id })}
          showFurniture={showFurniture}
          wallHeightFt={wallHeightFt}
        />

        <OrbitControls
          enablePan
          enableZoom
          enableRotate={mode !== 'street'}
          minDistance={10}
          maxDistance={300}
          target={[scene.plotWidthFt / 2, 0, scene.plotDepthFt / 2]}
        />

        {/* Subtle environment for softer shading */}
        <Environment preset="apartment" background={false} />
      </Canvas>

      {/* Controls overlay */}
      <div className="absolute left-3 top-3 z-10 flex flex-col gap-1 rounded-md border border-line bg-surface/90 p-1.5 text-[11px]">
        <div className="label">View</div>
        {(['orbit', 'cutaway', 'street'] as const).map((m) => (
          <button
            key={m}
            className={`rounded px-2 py-0.5 text-left capitalize hover:bg-surface-hover ${
              mode === m ? 'bg-brand-soft/60 text-brand' : ''
            }`}
            onClick={() => setMode(m)}
          >
            {m}
          </button>
        ))}
      </div>
      <div className="absolute right-3 top-3 z-10 flex flex-col gap-1 rounded-md border border-line bg-surface/90 p-1.5 text-[11px]">
        <label className="flex items-center gap-1">
          <input
            type="checkbox"
            checked={showFurniture}
            onChange={(e) => setShowFurniture(e.target.checked)}
          />
          Furniture
        </label>
        <label className="flex items-center gap-1">
          Wall height
          <input
            type="number"
            min={7}
            max={14}
            step={0.5}
            value={wallHeightFt}
            onChange={(e) => setWallHeightFt(parseFloat(e.target.value) || DEFAULT_WALL_HEIGHT_FT)}
            className="w-14 rounded border border-line px-1 py-0.5 text-right"
          />
          ft
        </label>
      </div>

      <div className="pointer-events-none absolute bottom-2 left-3 text-[10px] text-ink-muted">
        Pre-design aid — approximate 3D only.
      </div>
    </div>
  );
}

function cameraFor(mode: CameraMode, scene: SceneData) {
  const w = scene.plotWidthFt;
  const d = scene.plotDepthFt;
  if (mode === 'street') {
    return { position: [w / 2, 5.5, -18] as [number, number, number], fov: 55 };
  }
  return {
    position: [w * 0.95, d * 0.9, d * 1.3] as [number, number, number],
    fov: 40,
  };
}

function SceneGroup({
  scene,
  selectedRoomId,
  mode,
  onPickRoom,
  showFurniture,
  wallHeightFt,
}: {
  scene: SceneData;
  selectedRoomId: string | null;
  mode: CameraMode;
  onPickRoom: (id: string) => void;
  showFurniture: boolean;
  wallHeightFt: number;
}) {
  // In cutaway mode we clip the walls above 4 ft.
  const wallMaxTopFt = mode === 'cutaway' ? CUTAWAY_HEIGHT_FT : wallHeightFt;

  return (
    <group>
      {/* Plot ground */}
      <mesh
        receiveShadow
        position={[scene.plotWidthFt / 2, -0.01, scene.plotDepthFt / 2]}
        rotation={[-Math.PI / 2, 0, 0]}
      >
        <planeGeometry args={[scene.plotWidthFt + 6, scene.plotDepthFt + 6]} />
        <meshStandardMaterial color="#e2e8f0" />
      </mesh>

      {/* Plot boundary line */}
      <PlotEdge w={scene.plotWidthFt} d={scene.plotDepthFt} />

      {/* Slabs */}
      {scene.slabs.map((s) => {
        const selected = s.roomId === selectedRoomId;
        return (
          <mesh
            key={`slab-${s.roomId}`}
            position={[s.cx, 0.03, s.cy]}
            onClick={(e) => {
              e.stopPropagation();
              onPickRoom(s.roomId);
            }}
            castShadow={false}
            receiveShadow
          >
            <boxGeometry args={[s.sx, 0.05, s.sz]} />
            <meshStandardMaterial
              color={s.color}
              emissive={selected ? '#0f766e' : '#000'}
              emissiveIntensity={selected ? 0.25 : 0}
            />
          </mesh>
        );
      })}

      {/* Walls, clipped by mode */}
      {scene.walls.map((w, i) => {
        // Translate box so bottom sits on z plane; ensure the top is
        // clamped for cutaway.
        const bottomFt = w.cy - w.sy / 2;
        const topFt = Math.min(w.cy + w.sy / 2, wallMaxTopFt);
        if (topFt - bottomFt < 0.05) return null;
        const newSy = topFt - bottomFt;
        const newCy = (bottomFt + topFt) / 2;
        const selected = w.roomId === selectedRoomId;
        return (
          <mesh
            key={`wall-${w.roomId}-${i}`}
            position={[w.cx, newCy, w.cz]}
            castShadow
            receiveShadow
          >
            <boxGeometry args={[w.sx, newSy, w.sz]} />
            <meshStandardMaterial
              color={selected ? '#14b8a6' : w.exterior ? '#e5e4de' : '#f1efe9'}
              roughness={0.9}
              metalness={0.02}
            />
          </mesh>
        );
      })}

      {/* Furniture */}
      {showFurniture &&
        scene.furniture.map((f, i) => (
          <mesh
            key={`furn-${i}`}
            position={[f.cx, f.cz, f.cy]}
            castShadow
          >
            <boxGeometry args={[f.sx, f.sy, f.sz]} />
            <meshStandardMaterial color={f.color} roughness={0.7} />
          </mesh>
        ))}
    </group>
  );
}

function PlotEdge({ w, d }: { w: number; d: number }) {
  // Four line segments forming the plot rectangle on the ground.
  const y = 0.02;
  return (
    <group>
      {[
        [0, 0, w, 0],
        [w, 0, w, d],
        [w, d, 0, d],
        [0, d, 0, 0],
      ].map(([x1, z1, x2, z2], i) => (
        <mesh
          key={i}
          position={[(x1 + x2) / 2, y, (z1 + z2) / 2]}
        >
          <boxGeometry
            args={[
              Math.max(0.05, Math.abs(x2 - x1)),
              0.02,
              Math.max(0.05, Math.abs(z2 - z1)),
            ]}
          />
          <meshBasicMaterial color="#111827" />
        </mesh>
      ))}
    </group>
  );
}
