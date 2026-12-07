/** Each scene owns a gain node. Oscillators and decoded loops can share a crossfade. */
export type MusicScene = 'menu' | 'dungeon' | 'boss' | 'coin';
export type Theme = MusicScene | 'silent';
export type MusicTrack = { path: string; status: string; loop?: boolean };
export type TrackMap = Partial<Record<MusicScene, MusicTrack>>;

type Layer = {
  scene: MusicScene;
  gain: GainNode;
  source?: AudioBufferSourceNode;
  born: number;
};

const FADE = .78;

export class MusicLayers {
  private current?: Layer;
  private outgoing = new Map<Layer, ReturnType<typeof setTimeout>>();
  private loading?: AbortController;
  private failed = new Set<string>();
  private tracks: TrackMap = {};
  private base = '';
  private ctx: AudioContext;
  private output: GainNode;
  private fileStarted: () => void;

  constructor(ctx: AudioContext, output: GainNode, fileStarted: () => void) {
    this.ctx = ctx;
    this.output = output;
    this.fileStarted = fileStarted;
  }

  configure(tracks: TrackMap, base: string): void {
    const scene = this.current?.scene;
    const old = scene && this.tracks[scene];
    const next = scene && tracks[scene];
    const changed = this.base !== base || old?.path !== next?.path ||
      old?.status !== next?.status || old?.loop !== next?.loop;
    this.tracks = tracks;
    this.base = base;
    if (changed && scene) {
      if (next?.path) {
        try { this.failed.delete(new URL(next.path, base).href); } catch { /* Invalid paths keep the score fallback. */ }
      }
      this.select(scene, true);
    }
  }

  get synthInput(): GainNode | undefined {
    return this.current?.source ? undefined : this.current?.gain;
  }

  select(theme: Theme, reload = false): void {
    if (!reload && this.current?.scene === theme) return;
    this.loading?.abort();
    this.loading = undefined;
    if (theme === 'silent') {
      this.replace();
      return;
    }
    this.replace(this.createLayer(theme));
    const track = this.tracks[theme];
    if (!track || track.status !== 'ready' || !track.path) return;
    let url: URL;
    try { url = new URL(track.path, this.base); } catch { return; }
    if (this.failed.has(url.href)) return;
    const job = new AbortController();
    this.loading = job;
    void this.load(theme, url, track.loop !== false, job);
  }

  private async load(scene: MusicScene, url: URL, loop: boolean, job: AbortController): Promise<void> {
    try {
      const response = await fetch(url, { signal: job.signal });
      if (!response.ok) throw new Error('Audio unavailable');
      const data = await response.arrayBuffer();
      if (job.signal.aborted) return;
      const audio = await this.ctx.decodeAudioData(data);
      // Decoding can finish after another scene has already replaced this one.
      if (job.signal.aborted || this.loading !== job || this.ctx.state === 'closed') return;
      const layer = this.createLayer(scene);
      const source = this.ctx.createBufferSource();
      source.buffer = audio;
      source.loop = loop;
      source.connect(layer.gain);
      layer.source = source;
      source.start();
      this.replace(layer);
      this.fileStarted();
    } catch {
      if (!job.signal.aborted) this.failed.add(url.href);
    } finally {
      if (this.loading === job) this.loading = undefined;
    }
  }

  private createLayer(scene: MusicScene): Layer {
    const gain = this.ctx.createGain();
    const now = this.ctx.currentTime;
    gain.gain.setValueAtTime(0, now);
    gain.gain.linearRampToValueAtTime(1, now + FADE);
    gain.connect(this.output);
    return { scene, gain, born: now };
  }

  private replace(next?: Layer): void {
    const old = this.current;
    this.current = next;
    if (!old) return;
    const now = this.ctx.currentTime;
    const amount = Math.min(1, Math.max(0, (now - old.born) / FADE));
    old.gain.gain.cancelScheduledValues(now);
    old.gain.gain.setValueAtTime(amount, now);
    old.gain.gain.linearRampToValueAtTime(0, now + FADE);
    old.source?.stop(now + FADE + .01);
    const timer = setTimeout(() => {
      this.release(old);
      this.outgoing.delete(old);
    }, (FADE + .16) * 1000);
    this.outgoing.set(old, timer);
  }

  private release(layer: Layer): void {
    if (layer.source) {
      try { layer.source.stop(); } catch { /* Already stopped. */ }
      layer.source.disconnect();
      layer.source = undefined;
    }
    layer.gain.disconnect();
  }

  dispose(): void {
    this.loading?.abort();
    if (this.current) this.release(this.current);
    this.current = undefined;
    for (const [layer, timer] of this.outgoing) {
      clearTimeout(timer);
      this.release(layer);
    }
    this.outgoing.clear();
  }
}
