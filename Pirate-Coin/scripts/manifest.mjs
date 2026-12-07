// This is an explicit authoring command. The production build copies the checked-in
// public manifest without regenerating it, so a hand-delivered replacement survives.
import { access, mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { randomUUID } from 'node:crypto';

const sourceGroups = ['sprites', 'glyphs', 'terrain'];
const allowedStates = new Set(['temporary', 'ready', 'pending']);
const rootHere = resolve(dirname(fileURLToPath(import.meta.url)), '..');

const cover = {
  assetId: 'UI-00', name: '盐蚀港主视觉', kind: 'illustration',
  path: 'assets/ui/salt-harbor.webp', frame: [1672, 941], anchor: [0, 0],
  grid: [1, 1], animations: { idle: { row: 0, frames: 1, fps: 1 } },
  scale: 1, status: 'temporary', priority: 'P3',
  use: '港口主菜单背景，独立创作的横幅插画', alpha: '全不透明'
};

function isPair(value, test) {
  return Array.isArray(value) && value.length === 2 && value.every(test);
}

function isRecord(value) {
  return Boolean(value && typeof value === 'object' && !Array.isArray(value));
}

async function loadGroup(root, group) {
  const filename = join(root, 'src', 'assets', group + '.json');
  const json = JSON.parse(await readFile(filename, 'utf8'));
  if (!isRecord(json) || !Object.keys(json).length) {
    throw new Error(`Empty or invalid asset group: ${group}`);
  }
  return json;
}

async function verifyPath(root, id, entry) {
  if (!allowedStates.has(entry.status)) throw new Error(`Unknown asset status: ${id}`);
  if (entry.kind === 'procedural' && entry.path === null) return;
  const assetsDir = join(root, 'public', 'assets');
  if (typeof entry.path !== 'string' || !entry.path.startsWith('assets/') || entry.path.includes('\\')) {
    throw new Error(`Expected a site-relative assets/ path: ${id}`);
  }
  const file = resolve(root, 'public', entry.path);
  const local = relative(assetsDir, file);
  if (!local || local === '..' || local.startsWith('../') || local.startsWith('..\\')) {
    throw new Error(`Asset escapes public/assets: ${id}`);
  }
  if (entry.status !== 'pending') await access(file);
}

async function verifyImage(root, id, entry) {
  if (!isRecord(entry)) throw new Error(`Invalid image registration: ${id}`);
  await verifyPath(root, id, entry);
  if (!isPair(entry.frame, x => Number.isInteger(x) && x > 0) ||
      !isPair(entry.anchor, Number.isFinite) || !isRecord(entry.animations) ||
      !Object.keys(entry.animations).length) {
    throw new Error(`Invalid sprite metadata: ${id}`);
  }
  let columns = Infinity;
  let rows = Infinity;
  if (entry.status !== 'pending' && entry.path?.toLowerCase().endsWith('.png')) {
    const bytes = await readFile(join(root, 'public', entry.path));
    if (bytes.length < 24 || !bytes.subarray(0, 8).equals(Buffer.from([137,80,78,71,13,10,26,10]))) {
      throw new Error(`Expected real PNG bytes: ${id}`);
    }
    columns = bytes.readUInt32BE(16) / entry.frame[0];
    rows = bytes.readUInt32BE(20) / entry.frame[1];
    if (!Number.isInteger(columns) || !Number.isInteger(rows)) {
      throw new Error(`Frame size does not divide PNG sheet: ${id}`);
    }
  }
  for (const [name, clip] of Object.entries(entry.animations)) {
    if (!isRecord(clip) || !Number.isInteger(clip.row) || clip.row < 0 ||
        clip.row >= rows || !Number.isInteger(clip.frames) || clip.frames < 1 ||
        clip.frames > columns || !Number.isFinite(clip.fps) || clip.fps <= 0) {
      throw new Error(`Invalid clip or frame outside sheet: ${id}.${name}`);
    }
  }
}

export async function validateManifest(projectRoot, manifest) {
  const root = resolve(projectRoot);
  if (manifest?.version !== 1 || !isRecord(manifest.images) || !isRecord(manifest.music)) {
    throw new Error('Unsupported or incomplete asset manifest');
  }
  for (const scene of ['menu', 'dungeon', 'boss', 'coin']) {
    if (!isRecord(manifest.music[scene])) throw new Error(`Missing scene music: ${scene}`);
  }
  await Promise.all([
    ...Object.entries(manifest.images).map(([id, entry]) => verifyImage(root, id, entry)),
    ...Object.entries(manifest.music).map(([scene, track]) => verifyPath(root, scene, track))
  ]);
}

export async function buildManifest(projectRoot = rootHere) {
  const root = resolve(projectRoot);
  const images = { 'ui.cover': { ...cover } };
  const groups = await Promise.all(sourceGroups.map(name => loadGroup(root, name)));
  for (const group of groups) {
    for (const [id, entry] of Object.entries(group)) {
      if (Object.hasOwn(images, id)) throw new Error(`Duplicate image ID: ${id}`);
      images[id] = { scale: 1, ...entry };
    }
  }
  const music = await loadGroup(root, 'audio');
  const manifest = {
    version: 1,
    images,
    music,
    reference: [{ path: 'assets/reference/concept-board.png', usage: 'development-only' }]
  };
  await validateManifest(root, manifest);
  const dir = join(root, 'public', 'assets', 'manifests');
  await mkdir(dir, { recursive: true });
  const output = join(dir, 'ASSET_MANIFEST.json');
  const temp = join(dir, `.manifest-${randomUUID()}.tmp`);
  await writeFile(temp, JSON.stringify(manifest, null, 2) + '\n');
  await rename(temp, output);
  return manifest;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  if (process.argv[2] === '--check') {
    const root = resolve(process.argv[3] ?? rootHere);
    const file = join(root, 'public', 'assets', 'manifests', 'ASSET_MANIFEST.json');
    await validateManifest(root, JSON.parse(await readFile(file, 'utf8')));
    console.log('Runtime asset manifest and local files agree.');
  } else {
    const manifest = await buildManifest(process.argv[2] ?? rootHere);
    console.log(`Registered ${Object.keys(manifest.images).length} image entries and ${Object.keys(manifest.music).length} music cues.`);
  }
}
