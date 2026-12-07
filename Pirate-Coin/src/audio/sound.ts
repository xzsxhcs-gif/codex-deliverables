/* First-party synthesizer and a gesture-gated mixer for published music loops. */
import { MusicLayers } from './music-layers.ts';
import type { Theme, TrackMap } from './music-layers.ts';
export type { Theme, TrackMap } from './music-layers.ts';
type Channel = 'music' | 'sfx';
type Instrument = 'lute' | 'viol' | 'reed' | 'bell';
type Wave = OscillatorType | Instrument;
type Voice = { source: AudioScheduledSourceNode; envelope: GainNode; channel: Channel; ending: number };

const hz = (midi: number) => 440 * 2 ** ((midi - 69) / 12);
const limit = (value: number, fallback: number) =>
  Number.isFinite(value) ? Math.max(0, Math.min(1, value)) : fallback;
const beats = { menu: 56, dungeon: 72, boss: 94, coin: 50 };
const bassNotes = [38, 34, 41, 36, 38, 31, 33, 38];
// Eight bars in compound meter. Each row is [eighth note, MIDI pitch, duration in eighths].
const tune: number[][][] = [
  [[0, 62, 2], [3, 65, 1], [5, 64, 1]],
  [[0, 60, 3], [4, 57, 1.5]],
  [[1, 60, 1.5], [3, 65, 2]],
  [[0, 64, 1.5], [2, 62, 1], [4, 55, 1.5]],
  [[0, 57, 2], [3, 62, 1], [5, 65, 1]],
  [[0, 67, 2.7], [4, 65, 1.5]],
  [[0, 64, 1.5], [2, 61, 2], [5, 57, 1]],
  [[0, 62, 4.5]],
];
const timbres: Record<Instrument, number[]> = {
  lute: [0, 1, .54, .23, .05, .12, .04, .025],
  viol: [0, 1, .31, .19, .04, .08, .04],
  reed: [0, 1, .11, .32, .055, .09, .025],
  bell: [0, 1, .22, .034, .12, .04, .025],
};
const intervals: Record<string, number> = {
  hit: .045, crit: .07, death: .065, gun: .075, hurt: .19,
  warning: .32, menu: .055, clear: .4, phase: .6, first: 2.8, enemySlash: .11, pulse: .24, bell: .5, rest: .5,
};

export class Sound {
  private ctx?: AudioContext;
  private master?: GainNode;
  private musicBus?: GainNode;
  private sfxBus?: GainNode;
  private duckBus?: GainNode;
  private layers?: MusicLayers;
  private tracks: TrackMap = {};
  private base = '';
  private watching = false;
  private noiseBuffer?: AudioBuffer;
  private waves = new Map<string, PeriodicWave>();
  private voices = new Set<Voice>();
  private played = new Map<string, number>();
  private timer?: ReturnType<typeof setInterval>;
  private mode: Theme = 'menu';
  private music = .68;
  private sfx = .8;
  private muted = false;
  private active = false;
  private next = 0;
  private tick = 0;
  private variation = 0;

  setTracks(tracks: TrackMap = {}, base = typeof document === 'undefined' ? '' : document.baseURI): void {
    this.tracks = tracks;
    this.base = base;
    this.layers?.configure(tracks, base);
    this.startClock();
  }

  private readonly hide = () => this.suspend();
  private readonly visibility = () => { if (document.hidden) this.suspend(); };

  unlock(): void {
    if (typeof window === 'undefined' || document.hidden) return;
    if (!this.ctx) {
      const engine = window.AudioContext ||
        (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!engine) return;
      try {
        const ctx = new engine();
        this.ctx = ctx;
        this.master = ctx.createGain();
        this.musicBus = ctx.createGain();
        this.sfxBus = ctx.createGain();
        this.duckBus = ctx.createGain();
        this.duckBus.connect(this.musicBus);
        this.layers = new MusicLayers(ctx, this.duckBus, () => this.stopClock());
        this.layers.configure(this.tracks, this.base || document.baseURI);
        const limiter = ctx.createDynamicsCompressor();
        limiter.threshold.value = -13;
        limiter.knee.value = 12;
        limiter.ratio.value = 5;
        limiter.attack.value = .006;
        limiter.release.value = .15;
        this.musicBus.connect(this.master);
        this.sfxBus.connect(this.master);
        this.master.connect(limiter);
        limiter.connect(ctx.destination);
        const buffer = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate);
        const data = buffer.getChannelData(0);
        let state = 41981;
        for (let i = 0; i < data.length; i++) {
          state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
          data[i] = state / 0x80000000 - 1;
        }
        this.noiseBuffer = buffer;
        for (const [instrument, partials] of Object.entries(timbres)) {
          this.waves.set(instrument, ctx.createPeriodicWave(new Float32Array(partials.length), Float32Array.from(partials)));
        }
        this.config(this.music, this.sfx, this.muted);
      } catch {
        this.dispose();
        return;
      }
    }
    if (!this.watching) {
      window.addEventListener('blur', this.hide);
      window.addEventListener('pagehide', this.hide);
      document.addEventListener('visibilitychange', this.visibility);
      this.watching = true;
    }
    this.active = true;
    if (this.ctx.state !== 'running') {
      void this.ctx.resume().then(() => this.startClock()).catch(() => {});
    } else {
      this.startClock();
    }
  }

  config(music: number, sfx: number, muted: boolean): void {
    this.music = limit(music, this.music);
    this.sfx = limit(sfx, this.sfx);
    this.muted = Boolean(muted);
    if (!this.ctx || !this.master || !this.musicBus || !this.sfxBus) return;
    const now = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(this.muted ? 0 : .84, now, .02);
    this.musicBus.gain.setTargetAtTime(this.music ** 1.6 * .86, now, .028);
    this.sfxBus.gain.setTargetAtTime(this.sfx ** 1.45, now, .018);
    if (this.muted || !this.music) {
      this.stopClock();
      this.quiet('music');
    } else {
      this.startClock();
    }
  }

  theme(mode: Theme): void {
    if (mode === this.mode) return;
    this.stopClock();
    this.mode = mode;
    this.tick = 0;
    this.next = 0;
    if (mode === 'silent') this.layers?.select('silent');
    this.startClock();
  }

  suspend(): void {
    if (!this.active) return;
    this.active = false;
    this.stopClock();
    this.quiet('sfx');
    this.played.clear();
    const ctx = this.ctx;
    if (ctx && ctx.state !== 'closed') {
      void ctx.suspend().then(() => {
        // A new gesture may have arrived before the audio thread completed its suspension.
        if (this.active && this.ctx === ctx && ctx.state === 'suspended') {
          return ctx.resume().then(() => this.startClock());
        }
      }).catch(() => {});
    }
  }

  dispose(): void {
    if (this.watching) {
      window.removeEventListener('blur', this.hide);
      window.removeEventListener('pagehide', this.hide);
      document.removeEventListener('visibilitychange', this.visibility);
      this.watching = false;
    }
    this.active = false;
    this.stopClock();
    for (const { source, envelope } of this.voices) {
      source.onended = null;
      try { source.stop(); } catch { /* Already finished. */ }
      source.disconnect();
      envelope.disconnect();
    }
    this.voices.clear();
    this.played.clear();
    this.waves.clear();
    this.layers?.dispose();
    const ctx = this.ctx;
    if (ctx && ctx.state !== 'closed') void ctx.close().catch(() => {});
    this.layers = undefined;
    this.duckBus = undefined;
    this.next = 0;
    this.tick = 0;
    this.variation = 0;
    this.ctx = undefined;
    this.master = undefined;
    this.musicBus = undefined;
    this.sfxBus = undefined;
    this.noiseBuffer = undefined;
  }

  private quiet(channel?: Channel): void {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    for (const voice of this.voices) {
      if (channel && voice.channel !== channel) continue;
      if (voice.ending <= now + .035) continue;
      voice.envelope.gain.cancelScheduledValues(now);
      voice.envelope.gain.setTargetAtTime(.0001, now, .008);
      voice.ending = now + .032;
      voice.source.stop(voice.ending);
    }
  }

  private makeVoice(source: AudioScheduledSourceNode, channel: Channel, start: number,
    length: number, attack: number, gain: number, filter?: BiquadFilterNode): void {
    const ctx = this.ctx;
    const bus = channel === 'music' ? this.layers?.synthInput : this.sfxBus;
    if (!ctx || !bus) return;
    if (this.voices.size >= 48) {
      source.disconnect();
      filter?.disconnect();
      return;
    }
    const envelope = ctx.createGain();
    const tail = start + length;
    envelope.gain.setValueAtTime(.0001, start);
    envelope.gain.exponentialRampToValueAtTime(gain, start + Math.min(length * .45, attack));
    envelope.gain.exponentialRampToValueAtTime(.00012, tail);
    if (filter) {
      source.connect(filter);
      filter.connect(envelope);
    } else {
      source.connect(envelope);
    }
    envelope.connect(bus);
    const voice: Voice = { source, envelope, channel, ending: tail + .012 };
    this.voices.add(voice);
    source.onended = () => {
      this.voices.delete(voice);
      source.disconnect();
      filter?.disconnect();
      envelope.disconnect();
    };
    source.start(start);
    source.stop(voice.ending);
  }

  private tone(channel: Channel, start: number, wave: Wave, pitch: number, length: number,
    gain: number, attack = .006, finishPitch = pitch): void {
    if (!this.ctx || this.voices.size >= 48) return;
    const osc = this.ctx.createOscillator();
    const timbre = this.waves.get(wave);
    if (timbre) osc.setPeriodicWave(timbre);
    else osc.type = wave as OscillatorType;
    osc.frequency.setValueAtTime(pitch, start);
    if (pitch !== finishPitch) osc.frequency.exponentialRampToValueAtTime(finishPitch, start + length * .82);
    this.makeVoice(osc, channel, start, length, attack, gain);
  }

  private noise(channel: Channel, start: number, length: number, from: number, to: number,
    gain: number, q = .68, attack = .006): void {
    if (!this.ctx || !this.noiseBuffer || this.voices.size >= 48) return;
    const source = this.ctx.createBufferSource();
    source.buffer = this.noiseBuffer;
    source.loop = true;
    // Small rate changes and varying loop points keep successive grains distinct.
    source.loopStart = (this.variation++ % 17) / 48;
    source.playbackRate.value = .86 + (this.variation % 9) * .034;
    const filter = this.ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.Q.value = q;
    filter.frequency.setValueAtTime(from, start);
    filter.frequency.exponentialRampToValueAtTime(to, start + length);
    this.makeVoice(source, channel, start, length, attack, gain, filter);
  }

  private bell(channel: Channel, start: number, pitch: number, length: number, gain: number): void {
    this.tone(channel, start, 'bell', pitch, length, gain, .008);
    this.tone(channel, start + .006, 'sine', pitch * 2.71, length * .39, gain * .21, .003);
  }

  private stopClock(): void {
    if (this.timer !== undefined) clearInterval(this.timer);
    this.timer = undefined;
  }

  private startClock(): void {
    if (!this.ctx || !this.active || this.muted || !this.music || this.mode === 'silent' ||
      this.ctx.state !== 'running') return;
    this.layers?.select(this.mode);
    if (!this.layers?.synthInput || this.timer !== undefined) return;
    this.next = Math.max(this.ctx.currentTime + .035, this.next);
    this.timer = setInterval(() => this.scheduleMusic(), 90);
    this.scheduleMusic();
  }

  private scheduleMusic(): void {
    const ctx = this.ctx;
    const mode = this.mode;
    if (!ctx || mode === 'silent' || ctx.state !== 'running') return;
    const step = 60 / (beats[mode] * 3);
    // Dropped browser tasks resume on a fresh beat without replaying a burst of overdue notes.
    if (this.next < ctx.currentTime - .1) this.next = ctx.currentTime + .02;
    while (this.next < ctx.currentTime + .24) {
      const t = this.next;
      const part = this.tick % 6;
      const bar = Math.floor(this.tick / 6) % 8;
      const cycle = Math.floor(this.tick / 48) % 4;
      const bass = bassNotes[bar];
      if (mode === 'coin') {
        // A sparse major-third answer to the minor harbour theme; let the pickup chime ring.
        const pedal = [50, 48, 46, 45, 50, 53, 55, 50][bar];
        if (part === 0) {
          this.tone('music', t, 'viol', hz(pedal), step * 5.6, .105, .3);
          this.tone('music', t + .04, 'viol', hz(pedal + 7), step * 4.9, .044, .25);
        }
        if (part === 3 && bar % 2 === 1) this.bell('music', t, hz(pedal + 19), 1.35, .057);
        this.next += step;
        this.tick++;
        continue;
      }
      if (part === 0) {
        this.tone('music', t, 'viol', hz(bass), step * 5.9, mode === 'boss' ? .18 : .14, .1);
        if (mode === 'menu') {
          this.tone('music', t + step * 1.3, 'viol', hz(bass + 7), step * 4.4, .046, .24);
          if (bar === 0 || bar === 4) this.noise('music', t, step * 5.8, 510, 230, .034, .52, .38);
        }
        if (mode === 'boss') this.tone('music', t, 'sine', 124, .31, .29, .005, 46);
      }
      if (mode !== 'menu') {
        if (part === 0 || part === 3 || (mode === 'boss' && part === 5 && bar % 2 === 1)) {
          this.tone('music', t + .008, 'lute', hz(bass + (part === 3 ? 7 : 12)), step * 1.8, .14);
          this.noise('music', t, .12, part === 0 ? 620 : 1050, 220, mode === 'boss' ? .12 : .06);
        }
        if (mode === 'boss' && (part === 3 || (part === 4 && bar % 4 === 3))) {
          this.tone('music', t, 'triangle', 175, .19, .19, .005, 62);
        }
        if (part === 2 || part === 5) this.noise('music', t + .012, .055, 2800, 1020, .035);
      }
      for (const [on, note, duration] of tune[bar]) {
        if (on !== part) continue;
        if (mode === 'menu' && cycle % 2 === 0 && bar === 3 && on !== 4) continue;
        const octave = mode === 'boss' && cycle % 2 === 1 && bar > 5 ? 12 : 0;
        this.tone('music', t + .012, mode === 'boss' ? 'reed' : 'lute', hz(note + octave),
          step * (duration + .85), mode === 'boss' ? .099 : .128,
          mode === 'boss' ? .035 : .008);
        if (bar === 7 && on === 0 && cycle % 2 === 1) this.bell('music', t + step * 1.5, hz(note + 12), .95, .048);
      }
      this.tick++;
      this.next += step;
    }
  }

  play(name: string): void {
    if (!this.ctx || !this.active || this.muted || !this.sfx) return;
    const t = this.ctx.currentTime + .003;
    if (t - (this.played.get(name) ?? -10) < (intervals[name] ?? .035)) return;
    this.played.set(name, t);
    const tone = (wave: Wave, pitch: number, len: number, gain: number, end = pitch, delay = 0) =>
      this.tone('sfx', t + delay, wave, pitch, len, gain, .004, end);
    const grit = (from: number, to: number, len: number, gain: number, delay = 0) =>
      this.noise('sfx', t + delay, len, from, to, gain);
    const ring = (note: number, delay: number, length: number, gain: number) =>
      this.bell('sfx', t + delay, hz(note), length, gain);

    switch (name) {
      case 'menu':
        tone('lute', 312, .11, .085); tone('sine', 468, .095, .045, 452, .016); break;
      case 'club': case 'heavy':
        grit(340, 1140, .14, .34); tone('triangle', 144, .16, .24, 66); break;
      case 'twins': case 'twin':
        grit(3100, 920, .07, .24); tone('lute', 410, .06, .09, 190);
        grit(2020, 840, .056, .14, .054); break;
      case 'saber': case 'cutlass':
        grit(680, 3300, .12, .24); tone('sine', 1010, .105, .085, 672, .028); break;
      case 'clubSpecial': case 'heavySpecial':
        grit(400, 1670, .22, .41); tone('triangle', 180, .28, .36, 53);
        grit(940, 180, .17, .28, .1); break;
      case 'twinsSpecial': case 'twinSpecial':
        grit(2440, 810, .093, .26); tone('lute', 558, .093, .13, 280);
        grit(850, 2470, .063, .14, .026); break;
      case 'twinsBeat':
        // Follow-up cuts are emitted by active animation frames, so a roll can cancel them.
        grit(2800 + (this.variation % 4) * 140, 890, .071, .21);
        tone('lute', 605 + (this.variation % 3) * 50, .072, .083, 345); break;
      case 'saberSpecial': case 'cutlassSpecial':
        grit(540, 3180, .23, .31); tone('sine', 460, .14, .18, 920);
        tone('sine', 1320, .25, .105, 888, .07); break;
      case 'saberBeat':
        grit(1150, 3060, .082, .22); tone('sine', 1230, .147, .091, 610); break;
      case 'hit':
        tone('triangle', 180, .095, .34, 60); grit(1680, 370, .09, .33); break;
      case 'crit':
        tone('triangle', 240, .17, .34, 59); grit(2680, 550, .12, .39);
        ring(78, .018, .26, .14); break;
      case 'hurt':
        tone('reed', 247, .21, .28, 89); grit(1220, 270, .16, .24); break;
      case 'dodge':
        grit(930, 2480, .13, .31); tone('sine', 220, .1, .09, 325); break;
      case 'death':
        grit(1400, 290, .16, .24); tone('lute', 151, .16, .19, 54); break;
      case 'chest':
        grit(730, 1400, .18, .21); tone('lute', 162, .15, .2, 104);
        ring(62, .13, .49, .19); ring(69, .22, .62, .14); break;
      case 'coin':
        ring(81, 0, .38, .21); ring(88, .07, .47, .14); break;
      case 'phase':
        tone('reed', 76, 1.12, .27, 107); tone('viol', 114, .98, .17, 160, .08);
        grit(380, 1620, .69, .24); break;
      case 'first':
        if (this.duckBus) {
          const gain = this.duckBus.gain;
          gain.cancelScheduledValues(t);
          gain.setValueAtTime(gain.value, t);
          gain.linearRampToValueAtTime(.26, t + .12);
          gain.setValueAtTime(.26, t + 1.7);
          gain.linearRampToValueAtTime(1, t + 3.65);
        }
        tone('viol', hz(38), 2.3, .17);
        ring(62, .12, 1.3, .18); ring(65, .48, 1.3, .17);
        ring(69, .84, 1.55, .2); ring(74, 1.4, 2.18, .22);
        ring(78, 1.68, 1.89, .105); tone('viol', hz(50), 2.02, .115, hz(50), 1.38); break;
      case 'level':
        ring(62, 0, .3, .11); ring(65, .09, .36, .13); ring(72, .19, .55, .16); break;
      case 'gun':
        grit(2250, 320, .13, .37); tone('triangle', 218, .14, .21, 59); break;
      case 'enemySlash':
        grit(790, 1740, .12, .16); tone('lute', 268, .1, .074, 123); break;
      case 'pulse':
        tone('triangle', 126, .35, .22, 40); grit(830, 176, .22, .21); break;
      case 'bell':
        ring(45, 0, .99, .23); ring(64, .063, .61, .075); grit(681, 258, .12, .125); break;
      case 'rest':
        ring(61, 0, .63, .14); ring(68, .17, .71, .1); tone('viol', hz(49), .74, .075); break;
      case 'warning':
        tone('reed', 223, .17, .12, 209); tone('sine', 313, .1, .072, 296, .06); break;
      case 'clear':
        ring(57, 0, .38, .14); ring(62, .16, .71, .16); break;
      case 'fall':
        tone('viol', hz(50), .58, .21, hz(45));
        tone('viol', hz(38), 1.36, .24, hz(33), .35); grit(690, 120, .77, .14); break;
    }
  }
}
