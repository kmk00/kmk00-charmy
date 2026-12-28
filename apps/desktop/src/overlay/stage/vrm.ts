import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils, type VRM } from '@pixiv/three-vrm';
import { VRMAnimationLoaderPlugin, createVRMAnimationClip } from '@pixiv/three-vrm-animation';
import type { Emotion } from '../../shared/protocol';
import { getAvatarMapping, type AvatarMappingModel } from '../../shared/avatarMappings';
import type { HitZone, MouthFrame, Stage, StageDebugInfo, StageOptions, StageState } from './types';
import { resolveAvatarAsset } from './types';

type WeightMap = Record<string, number>;

// Mapowania emocji, ekspresji i visemów pochodzą z avatar-mappings.json (M3-03).
const MAPPING_SRC = getAvatarMapping('vrm', 'vrm-sample');
if (!MAPPING_SRC) throw new Error('Brak mapowania awatara vrm/vrm-sample w avatar-mappings.json');
const MAPPING: AvatarMappingModel = MAPPING_SRC;
const EMOTION_WEIGHTS: Record<Emotion, WeightMap> = Object.fromEntries(
  Object.entries(MAPPING.emotions).map(([key, value]) => [key, ((value as { weights?: WeightMap }).weights ?? {}) as WeightMap]),
) as Record<Emotion, WeightMap>;
const EXPR_KEYS: string[] = MAPPING.expressionKeys ?? ['happy', 'relaxed', 'angry', 'sad', 'surprised'];
const VOWEL_TO_PRESET: Record<string, string> = MAPPING.lipSync.vowelToPreset ?? { a: 'aa', i: 'ih', u: 'ou', e: 'ee', o: 'oh' };
const VISEMES: string[] = MAPPING.lipSync.visemes ?? ['aa', 'ih', 'ou', 'ee', 'oh'];

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** VRM 3D stage (three.js + @pixiv/three-vrm). Half-body framing, procedural idle. */
export class VrmStage implements Stage {
  readonly kind = 'vrm' as const;
  readonly model: string;
  private canvas: HTMLCanvasElement;
  private renderer: THREE.WebGLRenderer | null = null;
  private scene: THREE.Scene | null = null;
  private camera: THREE.PerspectiveCamera | null = null;
  private vrm: VRM | null = null;
  private lookTarget: THREE.Object3D | null = null;
  private width: number;
  private height: number;
  private scalePref: number;
  private disposed = false;
  private loaded = false;
  private raf = 0;
  private lastTime = 0;
  private log: (msg: string) => void;

  private emotion: Emotion = 'neutral';
  private intensity = 0.5;
  private exprCurrent: WeightMap = {};
  private exprTarget: WeightMap = {};
  private visemeCurrent: WeightMap = {};
  private mouth: MouthFrame = { open: 0, vowel: null };
  private blink = 1;
  private nextBlinkAt = 0;
  private blinkStart = -1;
  private lookTargetN = { x: 0, y: 0 };
  private look = { x: 0, y: 0 };
  private state: StageState = 'idle';
  private isVrm0 = false;
  private mixer: THREE.AnimationMixer | null = null;
  private motion: { name: string; start: number; dur: number } | null = null;

  // landmark data for hit testing
  private meta = { cx: 0, yMax: 0, h: 1, xMin: 0, xMax: 1, z: 0 };
  private rig: Record<string, THREE.Object3D | null> = {};

  constructor(options: StageOptions) {
    this.canvas = options.canvas;
    this.width = options.width;
    this.height = options.height;
    this.scalePref = options.scale || 1;
    this.log = options.onLog ?? (() => undefined);
    this.model = 'vrm-sample';
    this.applyEmotion('neutral', 0.4);
  }

  async load(): Promise<void> {
    const renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      alpha: true,
      antialias: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(this.width, this.height, false);
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.NoToneMapping;
    this.renderer = renderer;

    const scene = new THREE.Scene();
    this.scene = scene;

    const camera = new THREE.PerspectiveCamera(28, this.width / this.height, 0.1, 30);
    this.camera = camera;

    const hemi = new THREE.HemisphereLight(0xfff4fb, 0x8f8cad, 0.38);
    scene.add(hemi);
    const key = new THREE.DirectionalLight(0xffffff, 0.68);
    key.position.set(1.2, 2.4, 2.2);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0xffd9ec, 0.26);
    rim.position.set(-1.6, 1.6, -1.2);
    scene.add(rim);

    const lookTarget = new THREE.Object3D();
    scene.add(lookTarget);
    this.lookTarget = lookTarget;

    const loader = new GLTFLoader();
    loader.register((parser) => new VRMLoaderPlugin(parser));
    const url = resolveAvatarAsset('vrm', this.model);
    const gltf = await loader.loadAsync(url);
    if (this.disposed) return;
    const vrm = gltf.userData.vrm as VRM | undefined;
    if (!vrm) throw new Error('Plik nie zawiera modelu VRM');
    this.vrm = vrm;

    try {
      VRMUtils.removeUnnecessaryVertices(gltf.scene);
      VRMUtils.combineSkeletons?.(gltf.scene);
    } catch {
      /* optional optimisations */
    }
    vrm.scene.traverse((obj) => {
      obj.frustumCulled = false;
    });
    this.isVrm0 = vrm.meta?.metaVersion === '0';
    if (this.isVrm0) {
      VRMUtils.rotateVRM0(vrm);
    }
    scene.add(vrm.scene);
    vrm.scene.updateMatrixWorld(true);

    // VRoid VRM 0.x exports keep their main textures in extensions.VRM.materialProperties
    // instead of glTF pbrMetallicRoughness. three-vrm v3 leaves MToon uniforms.map empty
    // for such files, which renders a grey mannequin — rebuild those materials as
    // unlit MeshBasicMaterial with the original texture (the same look as VRoid's
    // sample thumbnails, and it keeps lip-sync morph targets working).
    if (this.isVrm0) {
      try {
        const parser = (gltf as any).parser;
        const vrmExt = parser.json?.extensions?.VRM;
        const matProps: any[] = vrmExt?.materialProperties ?? [];
        const byName = new Map<string, any>();
        for (const mp of matProps) {
          if (mp?.name) byName.set(String(mp.name), mp);
        }
        const replacements = new Map<any, { tex: any; old: any; color: number[] }>();
        vrm.scene.traverse((obj: any) => {
          const mat = obj.material;
          if (!mat || replacements.has(mat)) return;
          if (mat.uniforms?.map?.value) return;
          const mp = byName.get(String(mat.name ?? ''));
          const idx = mp?.textureProperties?._MainTex;
          if (typeof idx !== 'number' || idx < 0) return;
          replacements.set(mat, { tex: null, old: mat, color: mp?.vectorProperties?._Color ?? [1, 1, 1, 1] });
        });
        const json = parser.json || {};
        const loadTextureImage = async (texIndex: number): Promise<THREE.Texture | null> => {
          const source = json.textures?.[texIndex]?.source;
          const imgDef = json.images?.[source];
          if (!imgDef || imgDef.bufferView === undefined) return null;
          const buf = (await parser.getDependency('bufferView', imgDef.bufferView)) as ArrayBuffer;
          const blob = new Blob([buf], { type: imgDef.mimeType || 'image/png' });
          const url = URL.createObjectURL(blob);
          try {
            const tex = await new THREE.TextureLoader().loadAsync(url);
            tex.flipY = false;
            tex.colorSpace = THREE.SRGBColorSpace;
            tex.needsUpdate = true;
            return tex;
          } finally {
            URL.revokeObjectURL(url);
          }
        };
        await Promise.all(
          Array.from(replacements.entries()).map(async ([mat, rec]) => {
            try {
              const mp = byName.get(String(mat.name ?? ''));
              const texIndex = mp?.textureProperties?._MainTex;
              if (typeof texIndex === 'number' && texIndex >= 0) {
                rec.tex = await loadTextureImage(texIndex);
              }
              if (!rec.tex) this.log(`vrm0 texture missing for "${mat.name}" (idx ${texIndex})`);
            } catch (err) {
              this.log(`vrm0 texture load failed for "${mat.name}": ${String(err)}`);
            }
          }),
        );
        const newMats = new Map<any, THREE.Material>();
        for (const [oldMat, rec] of replacements) {
          let basic = newMats.get(oldMat);
          if (!basic) {
            if (rec.tex) rec.tex.colorSpace = THREE.SRGBColorSpace;
            basic = new THREE.MeshBasicMaterial({
              map: rec.tex ?? null,
              color: new THREE.Color(rec.color[0] ?? 1, rec.color[1] ?? 1, rec.color[2] ?? 1),
              transparent: !!oldMat.transparent,
              opacity: typeof oldMat.opacity === 'number' ? oldMat.opacity : 1,
              side: oldMat.side,
              depthWrite: oldMat.depthWrite,
              alphaTest: oldMat.alphaTest,
              toneMapped: false,
            });
            basic.name = oldMat.name;
            newMats.set(oldMat, basic);
          }
        }
        vrm.scene.traverse((obj: any) => {
          if (obj.material && newMats.has(obj.material)) obj.material = newMats.get(obj.material);
        });
        this.log(`vrm0 materials rebuilt as unlit: ${newMats.size}`);
      } catch (err) {
        this.log(`vrm0 material rebuild failed: ${String(err)}`);
      }
    }

    // Measure and frame upper body.
    const box = new THREE.Box3().setFromObject(vrm.scene);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const h = Math.max(0.1, size.y);
    const cx = center.x;
    const z = center.z;
    this.meta = { cx, yMax: box.max.y, h, xMin: box.min.x, xMax: box.max.x, z };

    const fovRad = THREE.MathUtils.degToRad(camera.fov);
    // Show roughly from the hips up, with some headroom below the speech bubble.
    const visibleH = h * 0.76 * this.scalePref;
    const targetY = box.min.y + h * 0.72;
    const dist = (visibleH / 2) / Math.tan(fovRad / 2);
    camera.position.set(cx, targetY, z + dist);
    camera.lookAt(cx, targetY, z);
    camera.updateProjectionMatrix();

    // Rig nodes for procedural motion.
    try {
      const humanoid = vrm.humanoid;
      this.rig = {
        hips: humanoid.getNormalizedBoneNode('hips'),
        spine: humanoid.getNormalizedBoneNode('spine'),
        chest: humanoid.getNormalizedBoneNode('chest'),
        neck: humanoid.getNormalizedBoneNode('neck'),
        head: humanoid.getNormalizedBoneNode('head'),
        leftShoulder: humanoid.getNormalizedBoneNode('leftShoulder'),
        rightShoulder: humanoid.getNormalizedBoneNode('rightShoulder'),
        leftUpperArm: humanoid.getNormalizedBoneNode('leftUpperArm'),
        rightUpperArm: humanoid.getNormalizedBoneNode('rightUpperArm'),
        leftLowerArm: humanoid.getNormalizedBoneNode('leftLowerArm'),
        rightLowerArm: humanoid.getNormalizedBoneNode('rightLowerArm'),
      };
    } catch (err) {
      this.log(`rig nodes unavailable: ${String(err)}`);
    }

    if (vrm.lookAt) {
      vrm.lookAt.target = lookTarget;
    }

    // Loop a bundled VRM Animation (idle_loop.vrma) when available; falls back
    // to the procedural arms-down idle below if the clip cannot be loaded.
    // NOTE: the public ChatVRM idle_loop.vrma is authored for a different rig
    // (VRM0) and distorts the VRM 1.0 sample avatar, so it is disabled for now.
    const ENABLE_VRMA_IDLE = false;
    this.mixer = null;
    try {
      if (!ENABLE_VRMA_IDLE) throw new Error('disabled (rig mismatch)');
      const animLoader = new GLTFLoader();
      animLoader.register((parser) => new VRMAnimationLoaderPlugin(parser));
      const vrmaGltf = await animLoader.loadAsync('./avatars/vrm/idle_loop.vrma');
      const vrmAnim = vrmaGltf.userData?.vrmAnimations?.[0];
      if (vrmAnim) {
        const clip = createVRMAnimationClip(vrmAnim, vrm);
        const mixer = new THREE.AnimationMixer(vrm.scene);
        const action = mixer.clipAction(clip);
        action.setLoop(THREE.LoopRepeat, Infinity);
        action.play();
        mixer.update(0);
        this.mixer = mixer;
        this.log('vrma idle animation loaded');
      }
    } catch (err) {
      this.log(`vrma idle unavailable, using procedural idle: ${String(err)}`);
    }

    this.exprCurrent = { happy: 0, relaxed: 0.1, angry: 0, sad: 0, surprised: 0 };
    this.nextBlinkAt = performance.now() / 1000 + 2 + Math.random() * 2;
    this.loaded = true;
    this.lastTime = performance.now();
    const loop = (t: number) => {
      if (this.disposed) return;
      try {
        this.tick(t);
      } catch (err) {
        this.log(`vrm tick error: ${String(err)}`);
      }
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
    this.log(`vrm loaded (height ${h.toFixed(2)}, dist ${dist.toFixed(2)}, meta ${vrm.meta?.metaVersion})`);
  }

  isLoaded(): boolean {
    return this.loaded;
  }

  setEmotion(emotion: Emotion, intensity: number): void {
    this.applyEmotion(emotion, intensity);
  }

  private applyEmotion(emotion: Emotion, intensity: number): void {
    this.emotion = emotion;
    this.intensity = clamp(intensity || 0.5, 0.1, 1);
    const raw = EMOTION_WEIGHTS[emotion] ?? EMOTION_WEIGHTS.neutral;
    const targets: WeightMap = {};
    for (const key of EXPR_KEYS) {
      const v = raw[key] ?? 0;
      targets[key] = v <= 0 ? 0 : clamp((0.2 + 0.8 * this.intensity) * v, 0, 1);
    }
    this.exprTarget = targets;
  }

  setState(state: StageState): void {
    this.state = state;
  }

  playMotion(motion: string | null | undefined): void {
    if (!motion) return;
    const spec = MAPPING.motions[motion];
    if (!spec) return;
    this.motion = { name: motion, start: performance.now() / 1000, dur: spec.durationS };
  }

  setMouth(frame: MouthFrame): void {
    this.mouth = frame;
  }

  lookAt(x: number, y: number): void {
    this.lookTargetN.x = clamp(x, -1, 1);
    this.lookTargetN.y = clamp(y, -1, 1);
  }

  clearLookAt(): void {
    this.lookTargetN.x = 0;
    this.lookTargetN.y = 0;
  }

  private setExpr(name: string, value: number): void {
    try {
      this.vrm?.expressionManager?.setValue(name, clamp(value, 0, 1));
    } catch {
      /* some models lack specific expressions */
    }
  }

  private tick(nowMs: number): void {
    if (!this.renderer || !this.scene || !this.camera || !this.vrm) return;
    const dt = Math.min(0.05, Math.max(0.001, (nowMs - this.lastTime) / 1000));
    this.lastTime = nowMs;
    const now = nowMs / 1000;
    const t = now;

    // Smooth look
    this.look.x = lerp(this.look.x, this.lookTargetN.x, 1 - Math.exp(-dt * 6));
    this.look.y = lerp(this.look.y, this.lookTargetN.y, 1 - Math.exp(-dt * 6));

    // Blink
    if (this.blinkStart < 0 && now >= this.nextBlinkAt) {
      this.blinkStart = now;
      this.nextBlinkAt = now + 2.4 + Math.random() * 3.2;
    }
    if (this.blinkStart >= 0) {
      const bt = (now - this.blinkStart) / 0.17;
      if (bt >= 1) {
        this.blink = 1;
        this.blinkStart = -1;
        if (Math.random() < 0.2) this.nextBlinkAt = now + 0.26;
      } else if (bt < 0.4) this.blink = 1 - bt / 0.4;
      else if (bt < 0.6) this.blink = 0;
      else this.blink = (bt - 0.6) / 0.4;
    }

    // Expressions (smoothed)
    const k = 1 - Math.exp(-dt * 9);
    for (const key of EXPR_KEYS) {
      const target = this.exprTarget[key] ?? 0;
      const cur = lerp(this.exprCurrent[key] ?? 0, target, k);
      this.exprCurrent[key] = cur;
      this.setExpr(key, cur);
    }

    // Visemes
    const vowelPreset = this.mouth.vowel ? VOWEL_TO_PRESET[this.mouth.vowel] : null;
    const open = clamp(this.mouth.open, 0, 1);
    for (const viseme of VISEMES) {
      const target = open * (vowelPreset === viseme ? 1 : vowelPreset ? 0 : 0.55);
      const cur = lerp(this.visemeCurrent[viseme] ?? 0, target, 1 - Math.exp(-dt * 22));
      this.visemeCurrent[viseme] = cur;
      this.setExpr(viseme, cur);
    }
    this.setExpr('blink', 1 - this.blink);

    // VRM Animation clip drives arms/hips when present.
    if (this.mixer) this.mixer.update(dt);

    // Relaxed arms-down base pose (VRM models are authored in T-pose).
    // VRM 0.x models are rotated 180° by rotateVRM0, which flips the arm axes.
    const { leftUpperArm, rightUpperArm, leftLowerArm, rightLowerArm } = this.rig;
    const armDir = this.isVrm0 ? -1 : 1;
    const armSway = Math.sin(t * 0.8) * 0.025;
    if (!this.mixer) {
      if (leftUpperArm) leftUpperArm.rotation.z = armDir * (-1.13 + armSway);
      if (rightUpperArm) rightUpperArm.rotation.z = armDir * (1.13 + armSway);
      if (leftLowerArm) leftLowerArm.rotation.y = armDir * -0.22;
      if (rightLowerArm) rightLowerArm.rotation.y = armDir * 0.22;
    }

    // Procedural motion + idle
    const { spine, chest, head, hips } = this.rig;
    let angX = 0;
    let angY = 0;
    let angZ = 0;
    let bodyZ = 0;
    let bob = 0;
    if (this.motion) {
      const p = clamp((now - this.motion.start) / this.motion.dur, 0, 1);
      const env = Math.sin(Math.PI * p);
      switch (this.motion.name) {
        case 'greet':
          angX = 0.16 * Math.sin(Math.PI * 2 * p);
          angZ = 0.08 * env;
          break;
        case 'nod':
          angX = 0.2 * Math.sin(Math.PI * 2 * p);
          break;
        case 'shake':
          angY = 0.28 * Math.sin(Math.PI * 2 * p) * (1 - p * 0.25);
          break;
        case 'laugh':
          angX = 0.05 + 0.06 * Math.sin(Math.PI * 4 * p);
          angZ = 0.06 * Math.sin(Math.PI * 4 * p);
          bob = 0.02 * Math.abs(Math.sin(Math.PI * 2 * p));
          break;
        case 'tease':
          angZ = 0.13 * env;
          angY = 0.08 * env;
          break;
        case 'turn_away':
          angY = -0.3 * env;
          bodyZ = -0.04 * env;
          break;
        case 'pout':
          angZ = 0.1 * env;
          angX = 0.06 * env;
          break;
        case 'think':
          angZ = 0.08 * env;
          angX = -0.07 * env;
          angY = 0.1 * env;
          break;
      }
      if (p >= 1) this.motion = null;
    }

    if (this.mixer) {
      // Clip provides the base idle; layer look-at and our expression motions on top.
      if (spine) {
        spine.rotation.y += this.look.x * 0.05;
        spine.rotation.z += bodyZ;
      }
      if (head) {
        head.rotation.x += -this.look.y * 0.08 + angX;
        head.rotation.y += this.look.x * 0.15 + angY;
        head.rotation.z += angZ;
      }
    } else {
      if (spine) {
        spine.rotation.z = Math.sin(t * 0.7) * 0.012 + bodyZ;
        spine.rotation.y = this.look.x * 0.06 + Math.sin(t * 0.45) * 0.02;
        spine.rotation.x = 0.012 * Math.sin(t * 0.9) + bob;
      }
      if (chest) {
        chest.rotation.z = Math.sin(t * 0.7 + 0.4) * 0.01;
      }
      if (head) {
        head.rotation.x = 0.02 * Math.sin(t * 0.9 + 0.5) - this.look.y * 0.1 + angX;
        head.rotation.y = this.look.x * 0.2 + Math.sin(t * 0.5 + 1) * 0.025 + angY;
        head.rotation.z = Math.sin(t * 0.6 + 0.3) * 0.015 + angZ;
      }
    }
    if (hips) {
      hips.position.y = (this.rig.hips?.userData?.baseY ?? (hips.userData.baseY = hips.position.y)) + bob * 0.3;
    }

    // Focus target for lookAt
    if (this.lookTarget && this.camera && this.meta) {
      const m = this.meta;
      const camZ = this.camera.position.z;
      this.lookTarget.position.set(
        m.cx + this.look.x * m.h * 0.45,
        m.yMax - m.h * 0.12 + this.look.y * m.h * 0.22,
        m.z + Math.abs(camZ - m.z) * 0.4,
      );
    }

    this.vrm.update(dt);
    this.renderer.render(this.scene, this.camera);
  }

  /** Project a world-space point to CSS pixels inside the canvas. */
  private projectPoint(wx: number, wy: number, wz: number): { x: number; y: number } {
    const v = new THREE.Vector3(wx, wy, wz);
    v.project(this.camera!);
    return { x: (v.x * 0.5 + 0.5) * this.width, y: (-v.y * 0.5 + 0.5) * this.height };
  }

  hitTest(clientX: number, clientY: number): HitZone | null {
    if (!this.camera || !this.vrm) return null;
    const rect = this.canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;
    const m = this.meta;
    const zFront = m.z + Math.min(0.2, (m.xMax - m.xMin) * 0.25);
    const top = this.projectPoint(m.cx, m.yMax, m.z);
    const chin = this.projectPoint(m.cx, m.yMax - m.h * 0.125, zFront);
    const shoulder = this.projectPoint(m.cx, m.yMax - m.h * 0.2, m.z);
    const headL = this.projectPoint(m.cx - m.h * 0.085, m.yMax - m.h * 0.06, zFront);
    const headR = this.projectPoint(m.cx + m.h * 0.085, m.yMax - m.h * 0.06, zFront);
    const bodyL = this.projectPoint(m.cx - m.h * 0.21, m.yMax - m.h * 0.32, m.z);
    const bodyR = this.projectPoint(m.cx + m.h * 0.21, m.yMax - m.h * 0.32, m.z);

    const headHalfW = Math.abs(headR.x - headL.x) / 2 + Math.abs(headR.x - headL.x) * 0.15;
    const headCx = (headL.x + headR.x) / 2;
    if (y >= top.y - 10 && y <= chin.y + 6 && Math.abs(x - headCx) <= headHalfW) {
      const cheekTop = chin.y - (chin.y - top.y) * 0.38;
      if (y > cheekTop) return 'cheek';
      return 'head';
    }
    const bodyCx = (bodyL.x + bodyR.x) / 2;
    const bodyHalfW = Math.abs(bodyR.x - bodyL.x) / 2;
    if (y > chin.y && y <= this.height - 2 && Math.abs(x - bodyCx) <= bodyHalfW * 1.05 && shoulder.y > top.y) {
      return 'body';
    }
    return null;
  }

  getDebugInfo(): StageDebugInfo {
    const parameters: string[] = [];
    try {
      const mgr: any = this.vrm?.expressionManager;
      const list = mgr?.expressions ?? [];
      for (const expr of list) {
        const name = String(expr?.expressionName ?? expr?.name ?? '');
        if (name) parameters.push(name);
      }
    } catch {
      /* ignore */
    }
    const activeTargets: Record<string, number> = {};
    for (const [key, value] of Object.entries(this.exprTarget)) activeTargets[key] = Number(value.toFixed(3));
    return {
      kind: 'vrm',
      model: this.model,
      loaded: this.loaded,
      parameters,
      activeEmotion: this.emotion,
      activeIntensity: Number(this.intensity.toFixed(2)),
      activeTargets,
      motion: this.motion?.name ?? null,
      notes: MAPPING.notes ?? [],
    };
  }

  dispose(): void {
    this.disposed = true;
    this.loaded = false;
    cancelAnimationFrame(this.raf);
    try {
      if (this.vrm) {
        this.scene?.remove(this.vrm.scene);
        VRMUtils.deepDispose(this.vrm.scene);
      }
    } catch {
      /* ignore */
    }
    try {
      this.renderer?.dispose();
    } catch {
      /* ignore */
    }
    this.vrm = null;
    this.scene = null;
    this.camera = null;
    this.renderer = null;
  }
}
