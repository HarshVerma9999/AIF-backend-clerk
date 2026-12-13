// The landing page's 3D scene in React Three Fiber. Loaded lazily, so the /app pages never download three.js.
import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { buildScene, CAM_BASE, LOOK_AT } from "@/landing/scene";
import type { InfoKind } from "@/landing/samples";

type Chips = { m: HTMLDivElement | null; s: HTMLDivElement | null };
interface Props { stampLine: string; selected: InfoKind | null; onPick: (k: InfoKind | null) => void }

function Scene({ stampLine, selected, onPick, chips }: Props & { chips: React.MutableRefObject<Chips> }) {
  const { gl, scene, camera, size } = useThree();
  const built = useMemo(() => buildScene(gl.capabilities.getMaxAnisotropy(), stampLine), [gl, stampLine]);
  useEffect(() => () => built.dispose(), [built]);
  useEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = env;
    return () => { scene.environment = null; env.dispose(); pmrem.dispose(); };
  }, [gl, scene]);
  const hovered = useRef<InfoKind | null>(null);
  const sel = useRef(selected); sel.current = selected;
  const ptr = useRef({ x: 0, y: 0 });
  const reduce = useMemo(() => matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  useEffect(() => {
    const f = (e: PointerEvent) => { ptr.current = { x: (e.clientX / innerWidth) * 2 - 1, y: (e.clientY / innerHeight) * 2 - 1 }; };
    addEventListener("pointermove", f);
    return () => removeEventListener("pointermove", f);
  }, []);
  const v = useMemo(() => new THREE.Vector3(), []);
  useFrame(({ clock }) => {
    if (!reduce) {
      camera.position.x += (CAM_BASE.x + ptr.current.x * 0.35 - camera.position.x) * 0.04;
      camera.position.y += (CAM_BASE.y - ptr.current.y * 0.2 - camera.position.y) * 0.04;
    }
    camera.lookAt(LOOK_AT);
    built.animate(clock.getElapsedTime(), reduce, hovered.current, sel.current);
    const place = (el: HTMLDivElement | null, w: THREE.Vector3) => {
      if (!el) return;
      v.copy(w).project(camera);
      el.style.left = `${((v.x + 1) / 2) * size.width}px`; el.style.top = `${((1 - v.y) / 2) * size.height}px`;
    };
    place(chips.current.m, built.chipAnchors.matched); place(chips.current.s, built.chipAnchors.notSure);
  });
  const setHover = (k: InfoKind | null) => { hovered.current = k; gl.domElement.style.cursor = k ? "pointer" : "default"; };
  return (
    <primitive object={built.root}
      onPointerMove={(e: { stopPropagation: () => void; object: THREE.Object3D }) => { e.stopPropagation(); setHover(e.object.userData.info ?? null); }}
      onPointerOut={() => setHover(null)}
      onClick={(e: { stopPropagation: () => void; object: THREE.Object3D }) => { e.stopPropagation(); onPick(e.object.userData.info ?? null); }} />
  );
}

export default function HeroCanvas(props: Props) {
  const chips = useRef<Chips>({ m: null, s: null });
  return (
    <div className="absolute inset-0">
      <Canvas shadows={{ type: THREE.PCFShadowMap }} dpr={[1, 2]} gl={{ antialias: true, alpha: true }}
        camera={{ fov: 24, near: 0.1, far: 100, position: CAM_BASE.toArray() }}
        onCreated={({ gl, camera }) => { gl.toneMapping = THREE.ACESFilmicToneMapping; gl.toneMappingExposure = 1.18; camera.lookAt(LOOK_AT); }}
        onPointerMissed={() => props.onPick(null)}>
        <Scene {...props} chips={chips} />
      </Canvas>
      <div ref={(el) => { chips.current.m = el; }} className="cf-chip"><i style={{ background: "#0F9F6E" }} />Matched · joined halves</div>
      <div ref={(el) => { chips.current.s = el; }} className="cf-chip"><i style={{ background: "#E59A2E" }} />Not sure · goes to a person</div>
    </div>
  );
}
