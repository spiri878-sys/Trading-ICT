// The robot is built from simple primitives (original design) and shows ONLY the real system state.
import * as THREE from "three";

export type RobotState = "ANALYZING" | "SCANNING" | "WAIT" | "BUY" | "SELL" | "NEWS_ALERT" |
  "POSITION_MONITORING" | "LEARNING" | "ERROR" | "DISCONNECTED";

export const STATE_STYLE: Record<RobotState, { color: number; label: string }> = {
  ANALYZING: { color: 0x3b82f6, label: "Analisi" },
  SCANNING: { color: 0x22d3ee, label: "Scansione" },
  WAIT: { color: 0xf59e0b, label: "Attesa" },
  BUY: { color: 0x22c55e, label: "BUY proposto" },
  SELL: { color: 0xef4444, label: "SELL proposto" },
  NEWS_ALERT: { color: 0xf97316, label: "Allerta notizie" },
  POSITION_MONITORING: { color: 0xa855f7, label: "Posizione in gestione" },
  LEARNING: { color: 0x14b8a6, label: "Apprendimento / osservazione" },
  ERROR: { color: 0xdc2626, label: "Errore" },
  DISCONNECTED: { color: 0x6b7280, label: "Disconnesso" },
};

export class Robot {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  private head = new THREE.Group();
  private body: THREE.Mesh;
  private eyes: THREE.Mesh[] = [];
  private antenna: THREE.Mesh;
  private armL = new THREE.Group();
  private armR = new THREE.Group();
  private ring: THREE.Mesh;
  private accent: THREE.MeshStandardMaterial;
  private state: RobotState = "ANALYZING";
  private raf = 0;
  private t0 = performance.now();

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    host.appendChild(this.renderer.domElement);
    this.camera.position.set(0, 1.6, 7);
    this.camera.lookAt(0, 1.1, 0);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x223344, 1.2));
    const dl = new THREE.DirectionalLight(0xffffff, 1.4);
    dl.position.set(3, 5, 4);
    this.scene.add(dl);

    const metal = new THREE.MeshStandardMaterial({ color: 0xc9d1d9, metalness: 0.6, roughness: 0.35 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x1f2937, metalness: 0.3, roughness: 0.6 });
    this.accent = new THREE.MeshStandardMaterial({ color: 0x3b82f6, emissive: 0x3b82f6, emissiveIntensity: 0.9 });

    this.body = new THREE.Mesh(new THREE.CylinderGeometry(0.75, 0.9, 1.5, 32), metal);
    this.body.position.y = 0.9;
    const chest = new THREE.Mesh(new THREE.CircleGeometry(0.28, 32), this.accent);
    chest.position.set(0, 1.0, 0.79);
    const headBox = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.9, 1.0), metal);
    const visor = new THREE.Mesh(new THREE.BoxGeometry(1.05, 0.38, 0.05), dark);
    visor.position.set(0, 0.02, 0.51);
    for (const x of [-0.26, 0.26]) {
      const e = new THREE.Mesh(new THREE.SphereGeometry(0.09, 20, 20), this.accent);
      e.position.set(x, 0.03, 0.55);
      this.eyes.push(e);
      this.head.add(e);
    }
    this.antenna = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 16), this.accent);
    this.antenna.position.y = 0.75;
    const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3), dark);
    stick.position.y = 0.58;
    this.head.add(headBox, visor, this.antenna, stick);
    this.head.position.y = 2.15;
    for (const [g, x] of [[this.armL, -0.95], [this.armR, 0.95]] as const) {
      const arm = new THREE.Mesh(new THREE.CapsuleGeometry(0.13, 0.8, 8, 16), metal);
      arm.position.y = -0.5;
      g.add(arm);
      g.position.set(x, 1.55, 0);
      this.scene.add(g);
    }
    this.ring = new THREE.Mesh(new THREE.TorusGeometry(1.4, 0.03, 8, 64), this.accent);
    this.ring.rotation.x = Math.PI / 2;
    this.ring.position.y = 0.05;
    this.scene.add(this.body, chest, this.head, this.ring);
    this.resize();
    window.addEventListener("resize", this.resize);
    this.loop();
  }

  setState(s: RobotState) {
    this.state = s in STATE_STYLE ? s : "ERROR";
    const c = STATE_STYLE[this.state].color;
    this.accent.color.setHex(c);
    this.accent.emissive.setHex(c);
  }

  private resize = () => {
    const w = this.host.clientWidth || 300, h = this.host.clientHeight || 300;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  };

  private loop = () => {
    const t = (performance.now() - this.t0) / 1000;
    const s = this.state;
    const reset = () => { this.head.rotation.set(0, 0, 0); this.armL.rotation.set(0, 0, 0); this.armR.rotation.set(0, 0, 0); };
    reset();
    this.accent.emissiveIntensity = 0.9;
    this.head.position.y = 2.15 + Math.sin(t * 1.5) * 0.03;
    switch (s) {
      case "ANALYZING": this.eyes.forEach((e, k) => (e.position.x = (k ? 0.26 : -0.26) + Math.sin(t * 3) * 0.08)); break;
      case "SCANNING": this.head.rotation.y = Math.sin(t * 1.2) * 0.6; break;
      case "WAIT": this.accent.emissiveIntensity = 0.5 + 0.3 * Math.sin(t * 1.2); break;
      case "BUY": this.armR.rotation.z = Math.PI * 0.85; break;
      case "SELL": this.armR.rotation.z = -0.3; this.armR.rotation.x = 0.4; this.head.rotation.x = 0.2; break;
      case "NEWS_ALERT": this.accent.emissiveIntensity = Math.sin(t * 10) > 0 ? 1.6 : 0.2; this.head.rotation.z = Math.sin(t * 8) * 0.05; break;
      case "POSITION_MONITORING": this.head.rotation.x = -0.1; this.armL.rotation.x = -0.6; this.armR.rotation.x = -0.6; break;
      case "LEARNING": this.ring.rotation.z = t * 0.8; this.head.rotation.x = 0.15; break;
      case "ERROR": this.accent.emissiveIntensity = Math.sin(t * 6) > 0 ? 1.4 : 0.1; this.head.rotation.z = 0.25; this.armL.rotation.z = -0.2; this.armR.rotation.z = 0.2; break;
      case "DISCONNECTED": this.accent.emissiveIntensity = 0.05; this.head.rotation.x = 0.45; this.head.position.y = 2.0; break;
    }
    this.ring.visible = s !== "DISCONNECTED";
    this.renderer.render(this.scene, this.camera);
    this.raf = requestAnimationFrame(this.loop);
  };

  dispose() {
    cancelAnimationFrame(this.raf);
    window.removeEventListener("resize", this.resize);
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}
