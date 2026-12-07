import {neutral} from '../core/combat.ts';
import type {Input} from '../core/combat.ts';
export class Controls {
  canvas: HTMLCanvasElement;
  enabled: () => boolean;
  keys = new Set<string>();
  mouse = false;
  specialHeld = false;
  touchMode = false;
  ax = 240;
  ay = 80;
  stickX = 0;
  stickY = 0;
  stickId: number|null = null;
  ids = new Map<number, string>();
  queued = new Set<string>();
  abort = new AbortController();
  pad: HTMLElement;
  constructor(canvas: HTMLCanvasElement, enabled: () => boolean) {
    this.canvas = canvas;
    this.enabled = enabled;
    const signal = this.abort.signal;
    const on = (el: EventTarget, type: string, cb: (ev: any) => void) => el.addEventListener(type, cb, {signal, passive: false});
    on(window, 'keydown', (e: KeyboardEvent) => {
      if (!enabled()) return;
      const key = e.code;
      if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space', 'KeyE'].includes(key)) {
        e.preventDefault();
        this.keys.add(key);
        if (!e.repeat && key === 'Space') this.queued.add('dodge');
        if (!e.repeat && key === 'KeyE') this.queued.add('use');
      }
    });
    on(window, 'keyup', (e: KeyboardEvent) => this.keys.delete(e.code));
    const aim = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      this.ax = (e.clientX-r.left)*480/r.width;
      this.ay = (e.clientY-r.top)*270/r.height;
    };
    on(canvas, 'pointermove', (e: PointerEvent) => {
      if (e.pointerType === 'mouse') {
        this.touchMode = false;
        aim(e);
      }
    });
    on(canvas, 'pointerdown', (e: PointerEvent) => {
      if (!enabled() || e.pointerType === 'touch') return;
      e.preventDefault();
      this.touchMode = false;
      aim(e);
      canvas.setPointerCapture?.(e.pointerId);
      if (e.button === 0) {
        this.mouse = true;
        this.queued.add('attack');
      }
      if (e.button === 2) {
        this.specialHeld = true;
        this.queued.add('special');
      }
    });
    on(window, 'pointerup', (e: PointerEvent) => {
      if (e.pointerType !== 'touch') {
        if (e.button === 0) this.mouse = false;
        if (e.button === 2) this.specialHeld = false;
      }
    });
    on(canvas, 'contextmenu', (e: Event) => e.preventDefault());
    this.pad = document.getElementById('stick')!;
    const motion = (e: PointerEvent) => {
      const r = this.pad.getBoundingClientRect(), x = (e.clientX-r.left-r.width*.5)/(r.width*.37), y = (e.clientY-r.top-r.height*.5)/(r.height*.37);
      const n = Math.max(1, Math.hypot(x, y));
      this.stickX = x/n;
      this.stickY = y/n;
      const k = this.pad.firstElementChild as HTMLElement;
      k.style.transform = 'translate('+this.stickX*19+'px,'+this.stickY*19+'px)';
    };
    on(this.pad, 'pointerdown', (e: PointerEvent) => {
      if (!enabled() || this.stickId !== null) return;
      e.preventDefault();
      this.touchMode = true;
      this.stickId = e.pointerId;
      this.pad.setPointerCapture(e.pointerId);
      motion(e);
    });
    on(this.pad, 'pointermove', (e: PointerEvent) => {
      if (this.stickId === e.pointerId) motion(e);
    });
    const release = (e: PointerEvent) => {
      if (e.pointerId === this.stickId) {
        this.stickId = null;
        this.stickX = this.stickY = 0;
        (this.pad.firstElementChild as HTMLElement).style.transform = '';
      }
      const action = this.ids.get(e.pointerId);
      if (action) {
        this.ids.delete(e.pointerId);
        document.getElementById(action)?.classList.remove('pressed');
      }
    };
    for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) on(window, ev, release);
    for (const [id, name] of [['atk', 'attack'], ['spec', 'special'], ['dodge', 'dodge'], ['use', 'use']]) {
      const el = document.getElementById(id)!;
      on(el, 'pointerdown', (e: PointerEvent) => {
        if (!enabled()) return;
        e.preventDefault();
        this.touchMode = true;
        el.setPointerCapture(e.pointerId);
        this.ids.set(e.pointerId, id);
        this.queued.add(name);
        el.classList.add('pressed');
      });
      on(el, 'contextmenu', (e: Event) => e.preventDefault());
    }
    on(window, 'blur', () => this.reset());
  }
  sample(): Input{
  const has = (...keys: string[]) => keys.some(k => this.keys.has(k))?1: 0, held = [...this.ids.values()];
  const i = {...neutral(), mx: this.stickX+has('KeyD', 'ArrowRight')-has('KeyA', 'ArrowLeft'), my: this.stickY+has('KeyS', 'ArrowDown')-has('KeyW', 'ArrowUp'), ax: this.ax, ay: this.ay, auto: this.touchMode, attack: this.mouse || held.includes('atk') || this.queued.has('attack'), special: this.specialHeld || held.includes('spec') || this.queued.has('special'), dodge: this.queued.has('dodge'), use: this.queued.has('use')};
  this.queued.clear();
  return i;
  }
  reset() {
    this.keys.clear();
    this.mouse = this.specialHeld = false;
    this.queued.clear();
    this.ids.clear();
    this.stickId = null;
    this.stickX = this.stickY = 0;
    if (this.pad)(this.pad.firstElementChild as HTMLElement).style.transform = '';
    document.querySelectorAll('#touchpad .pressed').forEach(e => e.classList.remove('pressed'));
  }
  dispose() {
    this.reset();
    this.abort.abort();
  }
}
