// The paper-counterfoil scene of the landing page, ported from dashboard/prototype/landing-hero.html (the approved
// reference). Plain three.js builders; HeroCanvas.tsx renders them inside a React Three Fiber <Canvas>.
// The slip contents are fixed sample documents, labelled as samples on the page.
import * as THREE from "three";

import { TRADES, type InfoKind, type Trade } from "@/landing/samples";

export type { InfoKind };

const SW = 1.6, SD = 1.0, ST = 0.012; // slip width, depth, thickness
export const CAM_BASE = new THREE.Vector3(2.9, 3.8, 8.7);
export const LOOK_AT = new THREE.Vector3(0.6, 0.85, -0.35);
export const NS_BASE = new THREE.Vector3(1.75, 1.0, -1.6);

function canvas(w: number, h: number) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  return [c, c.getContext("2d") as CanvasRenderingContext2D] as const;
}
const noRay = (o: THREE.Object3D) => { o.raycast = () => {}; };

export function buildScene(maxAnisotropy: number, stampLine: string) {
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const root = new THREE.Group();
  const disposables: { dispose: () => void }[] = [];
  const tex = (c: HTMLCanvasElement) => { const t = new THREE.CanvasTexture(c); disposables.push(t); return t; };

  const key = new THREE.DirectionalLight(0xfff8ef, 1.5);
  key.position.set(-1.6, 9, 3.2); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 10; key.shadow.bias = -0.0004;
  Object.assign(key.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 20 });
  root.add(key, new THREE.HemisphereLight(0xffffff, 0xdfe6ee, 0.35));

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({ opacity: 0.075 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; noRay(floor); root.add(floor);

  const [rc, rg] = canvas(256, 256);
  const gr = rg.createRadialGradient(128, 128, 10, 128, 128, 128);
  gr.addColorStop(0, "rgba(30,41,59,0.28)"); gr.addColorStop(1, "rgba(30,41,59,0)"); rg.fillStyle = gr; rg.fillRect(0, 0, 256, 256);
  const contact = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 2.2), new THREE.MeshBasicMaterial({ map: tex(rc), transparent: true, depthWrite: false }));
  contact.rotation.x = -Math.PI / 2; contact.position.set(-0.35, 0.002, 0.05); noRay(contact); root.add(contact);

  const [gc, gg] = canvas(256, 256); const im = gg.createImageData(256, 256);
  for (let i = 0; i < im.data.length; i += 4) { const v = 200 + Math.random() * 55; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
  gg.putImageData(im, 0, 0); const grain = tex(gc); grain.wrapS = grain.wrapT = THREE.RepeatWrapping; grain.repeat.set(3, 2);

  function slipTexture(kind: "ours" | "broker", tr: Trade, opts: { qty?: string; diff?: string } = {}) {
    const w = 1024, h = 640; const [c, g] = canvas(w, h); const ours = kind === "ours";
    g.fillStyle = ours ? "#FCFCFA" : "#FFFEF9"; g.fillRect(0, 0, w, h);
    g.fillStyle = ours ? "#0F172A" : "#F1F5F9"; g.fillRect(0, 0, w, 96);
    g.fillStyle = ours ? "#34D399" : "#0B8BC9"; g.fillRect(40, 38, 22, 22);
    g.fillStyle = ours ? "#F8FAFC" : "#0F172A"; g.font = "600 34px Inter"; g.fillText(ours ? "OUR BOOKING" : "TRADE CONFIRMATION", 80, 60);
    g.font = '500 26px "JetBrains Mono"'; g.fillStyle = ours ? "#94A3B8" : "#56657A"; g.textAlign = "right";
    g.fillText(ours ? "DESK LDN-EQ-2" : tr.brk, w - 40, 60); g.textAlign = "left";
    const F: [string, string][] = [["TRADE DATE", "11 DEC 2026"], ["SETTLES", "14 DEC 2026 · T+1"], ["ISIN", tr.isin], ["SIDE", tr.side],
      ["QUANTITY", opts.qty || tr.qty], ["PRICE GBP", tr.px], ["EXEC TIME", tr.t], ["ORDER REF", tr.ref]];
    F.forEach((f, i) => {
      const x = 40 + (i % 2) * 480, y = 150 + Math.floor(i / 2) * 92;
      g.fillStyle = "#8A97A8"; g.font = "600 22px Inter"; g.fillText(f[0], x, y);
      const diff = opts.diff === f[0];
      if (diff) { g.fillStyle = "rgba(229,154,46,.22)"; g.fillRect(x - 8, y + 10, 400, 46); }
      g.fillStyle = diff ? "#B45F06" : "#0F172A"; g.font = '600 36px "JetBrains Mono"'; g.fillText(f[1], x, y + 46);
    });
    let x = 40; g.fillStyle = "#1E293B";
    while (x < 420) { const bw = 2 + Math.floor(rnd() * 5); if (rnd() > 0.35) g.fillRect(x, 560, bw, 50); x += bw + 2; }
    g.fillStyle = "#94A3B8"; g.font = '500 20px "JetBrains Mono"'; g.fillText(ours ? "BK-" + tr.ref.slice(3) + "-A" : "CF-" + tr.ref.slice(3) + "-B", 450, 600);
    const px = ours ? w - 14 : 14; g.fillStyle = "#E2E8F0";
    for (let y = 18; y < h; y += 30) { g.beginPath(); g.arc(px, y, 6, 0, Math.PI * 2); g.fill(); }
    g.strokeStyle = "#CBD5E1"; g.setLineDash([2, 10]); g.lineWidth = 2; g.beginPath();
    g.moveTo(ours ? w - 30 : 30, 0); g.lineTo(ours ? w - 30 : 30, h); g.stroke(); g.setLineDash([]);
    const t = tex(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAnisotropy; return t;
  }
  function stampTexture() {
    const [c, g] = canvas(512, 200);
    g.strokeStyle = "rgba(15,159,110,.85)"; g.lineWidth = 10; g.strokeRect(14, 14, 484, 172); g.lineWidth = 3; g.strokeRect(30, 30, 452, 140);
    g.fillStyle = "rgba(15,159,110,.88)"; g.font = "600 74px Inter"; g.textAlign = "center"; g.fillText("MATCHED", 256, 118);
    g.font = '500 24px "JetBrains Mono"'; g.fillText(stampLine, 256, 156);
    g.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(0,0,0,${Math.random() * 0.6})`; g.fillRect(Math.random() * 512, Math.random() * 200, 2, 2); }
    const t = tex(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }

  const slipGeo = new THREE.BoxGeometry(SW, ST, SD); disposables.push(slipGeo);
  const edgeMat = new THREE.MeshStandardMaterial({ color: 0xf1f1ee, roughness: 0.9 }); disposables.push(edgeMat);
  const slipMesh = (t: THREE.Texture) => {
    const top = new THREE.MeshStandardMaterial({ map: t, roughness: 0.82, bumpMap: grain, bumpScale: 0.6 }); disposables.push(top);
    const m = new THREE.Mesh(slipGeo, [edgeMat, edgeMat, top, edgeMat, edgeMat, edgeMat]);
    m.castShadow = true; m.receiveShadow = true; return m;
  };
  const pairGroup = (tr: Trade, opts = {}) => {
    const grp = new THREE.Group(); const a = slipMesh(slipTexture("ours", tr)); const b = slipMesh(slipTexture("broker", tr, opts));
    a.position.x = -SW / 2; b.position.x = SW / 2; grp.add(a, b); return { grp, a, b };
  };

  // the matched stack
  const stack = new THREE.Group(); stack.position.set(-0.35, 0, 0.05); root.add(stack);
  const plainOurs = slipTexture("ours", TRADES[0]), plainBroker = slipTexture("broker", TRADES[0]);
  const clickables: THREE.Mesh[] = [];
  const tag = (m: THREE.Mesh, kind: InfoKind) => { m.userData.info = kind; clickables.push(m); };
  const NSTACK = 22;
  for (let i = 0; i < NSTACK; i++) {
    const grp = new THREE.Group(); const a = slipMesh(plainOurs), b = slipMesh(plainBroker);
    a.position.x = -SW / 2; b.position.x = SW / 2; grp.add(a, b); tag(a, "stack"); tag(b, "stack");
    grp.position.set((rnd() - 0.5) * 0.05, ST / 2 + i * (ST + 0.001), (rnd() - 0.5) * 0.04); grp.rotation.y = (rnd() - 0.5) * 0.035; stack.add(grp);
  }
  let stackTop = ST / 2 + NSTACK * (ST + 0.001);
  const top = pairGroup(TRADES[0]); top.grp.position.set(0, stackTop, 0); top.grp.rotation.y = 0.012; stack.add(top.grp); stackTop += ST + 0.001;
  tag(top.a, "ours"); tag(top.b, "broker");
  const stampMat = new THREE.MeshStandardMaterial({ map: stampTexture(), transparent: true, roughness: 0.9, depthWrite: false }); disposables.push(stampMat);
  const stamp = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.43), stampMat);
  stamp.rotation.x = -Math.PI / 2; stamp.rotation.z = 0.12; stamp.position.set(0.85, stackTop + 0.002, 0.18); noRay(stamp); stack.add(stamp);

  // the not-sure pair, lifted off, with a visible gap and an amber tab
  const ns = pairGroup(TRADES[2], { qty: "1,520", diff: "QUANTITY" });
  ns.grp.position.copy(NS_BASE); ns.grp.rotation.set(0.36, -0.28, 0.04); root.add(ns.grp);
  ns.a.position.x = -SW / 2 - 0.16; ns.b.position.x = SW / 2 + 0.16; tag(ns.a, "ns"); tag(ns.b, "ns");
  const tab = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.02, 0.16), new THREE.MeshPhysicalMaterial({ color: 0xf2a33a, roughness: 0.35, clearcoat: 0.6 }));
  tab.position.set(SW / 2 + 0.16 + 0.45, 0.012, -SD / 2 - 0.02); tab.castShadow = true; noRay(tab); ns.grp.add(tab);

  // the incoming pair: two halves glide in, join and drop onto the stack every 3.6 s
  const inc = pairGroup(TRADES[3]); root.add(inc.grp); tag(inc.a, "inc"); tag(inc.b, "inc");
  const easeIO = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const above = new THREE.Vector3(stack.position.x, stackTop + 0.6, stack.position.z + 0.05);
  const start = new THREE.Vector3(-0.2, 2.0, 1.4);
  const rest = new THREE.Vector3(stack.position.x + 0.01, stackTop + ST / 2 + 0.003, stack.position.z);
  function placeIncoming(t: number) {
    const { grp, a, b } = inc; const L = THREE.MathUtils.lerp;
    if (t < 0.45) {
      const k = easeIO(t / 0.45); grp.position.lerpVectors(start, above, k);
      const gap = L(2.4, 0.22, k); a.position.x = -SW / 2 - gap; b.position.x = SW / 2 + gap; grp.rotation.set(L(0.5, 0.1, k), L(-0.25, 0, k), 0);
    } else if (t < 0.6) {
      const k = easeIO((t - 0.45) / 0.15); grp.position.copy(above);
      const gap = L(0.22, 0, k); a.position.x = -SW / 2 - gap; b.position.x = SW / 2 + gap; grp.rotation.set(0.1 * (1 - k), 0, 0);
    } else if (t < 0.85) {
      const k = easeIO((t - 0.6) / 0.25); a.position.x = -SW / 2; b.position.x = SW / 2; grp.position.lerpVectors(above, rest, k); grp.rotation.set(0, 0.01, 0);
    } else grp.position.copy(rest);
  }

  // hover and selection tint, eased as in the prototype
  const glow = new Map<THREE.Mesh, number>();
  function tint(hovered: InfoKind | null, selected: InfoKind | null) {
    for (const m of clickables) {
      const info = m.userData.info as InfoKind; const want = Math.min((info === hovered ? 1 : 0) + (info === selected ? 0.8 : 0), 1);
      const g0 = glow.get(m) ?? 0; const g = g0 + (want - g0) * 0.18; glow.set(m, g);
      const amber = info === "ns"; ((m.material as THREE.Material[])[2] as THREE.MeshStandardMaterial).emissive.setRGB((amber ? 0.2 : 0.03) * g, (amber ? 0.12 : 0.07) * g, (amber ? 0.02 : 0.12) * g);
    }
    return Math.max(glow.get(ns.a) ?? 0, glow.get(ns.b) ?? 0);
  }

  let cycleStart = 0;
  function animate(t: number, reduce: boolean, hovered: InfoKind | null, selected: InfoKind | null) {
    const lift = tint(hovered, selected);
    if (reduce) { inc.grp.visible = false; return; }
    ns.grp.position.y = NS_BASE.y + Math.sin(t * 1.1) * 0.05 + lift * 0.08; ns.grp.rotation.z = 0.04 + Math.sin(t * 0.8) * 0.02;
    const ct = (t - cycleStart) / 3.6; if (ct >= 1) cycleStart = t; placeIncoming(Math.min(ct, 1));
  }

  const chipAnchors = {
    matched: new THREE.Vector3(stack.position.x - 1.0, 0.02, stack.position.z + 0.75),
    notSure: new THREE.Vector3(NS_BASE.x + 0.3, NS_BASE.y + 0.7, NS_BASE.z - 0.2),
  };
  const dispose = () => disposables.forEach((d) => d.dispose());
  return { root, animate, chipAnchors, dispose };
}
