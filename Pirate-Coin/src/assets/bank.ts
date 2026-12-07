export type Sheet = {path: string|null, frame: [number, number], anchor: [number, number], animations: Record<string, {row: number, frames: number, fps: number}>, status: string, scale?: number, mount?: [number, number], grip?: [number, number], tip?: [number, number]};
export class Bank {
  images: Record<string, HTMLImageElement >= {};
  def: Record<string, Sheet >= {};
  music: Record<string, any >= {};
  async load() {
    const embedded = document.getElementById('assetpack');
    const m = embedded ? JSON.parse(embedded.textContent ?? '{}'): await this.fetchManifest();
    this.def = m.images;
    this.music = m.music;
    await Promise.all(Object.entries(this.def).map(async([key, v]) => {
      if (!v.path || v.status === 'pending') return;
      const img = new Image();
      await new Promise<void>(done => {
        img.onload = () => {
          if (img.naturalWidth >= v.frame[0] && img.naturalHeight >= v.frame[1]) this.images[key] = img;
          done();
        };
        img.onerror = () => done();
        img.src = v.path!;
      });
    }));
  }
  private async fetchManifest() {
    const response = await fetch('./assets/manifests/ASSET_MANIFEST.json');
    if (!response.ok) throw Error('资源目录读取失败');
    return response.json();
  }
  path(key: string) {
    return this.def[key]?.path ?? '';
  }
  draw(ctx: CanvasRenderingContext2D, key: string, x: number, y: number, anim = 'idle', time = 0, flip = false, scale = 1, flash = false, progress?: number) {
    const v = this.def[key], original = this.images[key];
    if (!v || !original) return;
    const seq = v.animations[anim] ?? v.animations.idle;
    if (!seq) return;
    const frame = progress !== undefined ? Math.min(seq.frames-1, Math.floor(Math.max(0, progress)*seq.frames)): Math.floor(Math.max(0, time)*seq.fps)%seq.frames;
    let image: CanvasImageSource = original;
    if (flash) {
      if (!this.whites.has(key)) {
        const c = document.createElement('canvas');
        c.width = original.naturalWidth;
        c.height = original.naturalHeight;
        const b = c.getContext('2d')!;
        b.drawImage(original, 0, 0);
        b.globalCompositeOperation = 'source-atop';
        b.fillStyle = '#fff4d7';
        b.fillRect(0, 0, c.width, c.height);
        this.whites.set(key, c);
      }
      image = this.whites.get(key)!;
    }
    const [w, h] = v.frame;
    ctx.save();
    ctx.translate(Math.round(x), Math.round(y));
    scale *= v.scale ?? 1;
    ctx.scale(flip ? -scale: scale, scale);
    ctx.drawImage(image, frame*w, seq.row*h, w, h, -v.anchor[0], -v.anchor[1], w, h);
    ctx.restore();
  }
  whites = new Map<string, HTMLCanvasElement>();
}
