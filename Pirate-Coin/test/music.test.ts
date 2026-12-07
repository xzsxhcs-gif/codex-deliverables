import { strict as assert } from 'node:assert';
import { setImmediate as nextTurn } from 'node:timers/promises';
import test from 'node:test';
import { MusicLayers } from '../src/audio/music-layers.ts';

// Simulate an audio device for the mixer state tests. The browser test measures real samples.
class TestGain {
  ramps: number[] = [];
  gain = {
    setValueAtTime() {},
    cancelScheduledValues() {},
    linearRampToValueAtTime: (value: number) => this.ramps.push(value),
  };
  connect() {}
  disconnect() {}
}

class TestSource {
  buffer?: AudioBuffer;
  loop = false;
  started = false;
  stopped = false;
  connect() {}
  disconnect() {}
  start() { this.started = true; }
  stop() { this.stopped = true; }
}

function device(decode: (bytes: ArrayBuffer) => Promise<AudioBuffer>) {
  const sources: TestSource[] = [];
  const ctx = {
    state: 'running', currentTime: 1,
    createGain: () => new TestGain(),
    createBufferSource() {
      const source = new TestSource();
      sources.push(source);
      return source;
    },
    decodeAudioData: decode,
  };
  return { ctx: ctx as unknown as AudioContext, sources };
}

const root = 'https://unit.invalid/subdir/';
const track = (path: string) => ({ status: 'ready', path, loop: true });
const buffer = (length: number) => ({ length } as AudioBuffer);

test('a late decode from a previous room cannot replace the current loop', { timeout: 2500 }, async t => {
  const decodingOld = Promise.withResolvers<void>();
  const oldResult = Promise.withResolvers<AudioBuffer>();
  const newStarted = Promise.withResolvers<void>();
  const { ctx, sources } = device(async bytes => {
    if (new Uint8Array(bytes)[0] === 1) {
      decodingOld.resolve();
      return oldResult.promise;
    }
    return buffer(20);
  });
  const mixer = new MusicLayers(ctx, ctx.createGain(), () => newStarted.resolve());
  t.after(() => mixer.dispose());
  mixer.configure({
    menu: track('data:application/octet-stream;base64,AQ=='),
    dungeon: track('data:application/octet-stream;base64,Ag=='),
  }, root);
  mixer.select('menu');
  await decodingOld.promise;
  const menuGain = mixer.synthInput as unknown as TestGain;
  assert.deepEqual(menuGain.ramps, [1]);
  mixer.select('dungeon');
  assert.equal(menuGain.ramps.at(-1), 0);
  await newStarted.promise;
  oldResult.resolve(buffer(10));
  await nextTurn();
  assert.equal(sources.length, 1);
  assert.equal(sources[0].buffer?.length, 20);
  assert.equal(sources[0].started, true);
  assert.equal(sources[0].loop, true);
  assert.equal(mixer.synthInput, undefined);
  mixer.select('silent');
  assert.equal(sources[0].stopped, true);
});

test('pending and missing tracks keep the synth active without retrying on every room entry', async t => {
  const requests: string[] = [];
  let decodes = 0;
  const fetchMock = t.mock.method(globalThis, 'fetch', async (input: URL) => {
    requests.push(String(input));
    return new Response(null, { status: 404 });
  });
  const { ctx, sources } = device(async () => { decodes++; return buffer(1); });
  const mixer = new MusicLayers(ctx, ctx.createGain(), () => assert.fail('unexpected file playback'));
  t.after(() => mixer.dispose());
  mixer.configure({
    menu: { ...track('assets/audio/music/the_coinless.mp3'), status: 'pending' },
    boss: track('assets/audio/music/the_gilded_tyrant.mp3'),
  }, root);
  mixer.select('menu');
  assert.ok(mixer.synthInput);
  assert.equal(fetchMock.mock.callCount(), 0);
  mixer.select('boss');
  await nextTurn();
  assert.ok(mixer.synthInput);
  mixer.select('menu');
  mixer.select('boss');
  await nextTurn();
  assert.deepEqual(requests, [root + 'assets/audio/music/the_gilded_tyrant.mp3']);
  assert.equal(decodes, 0);
  assert.equal(sources.length, 0);
  assert.ok(mixer.synthInput);
});
