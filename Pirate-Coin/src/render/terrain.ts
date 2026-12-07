/** Original pixel scenery. All coordinates are on a 480 x 270, one-pixel grid. */
type Point = [number, number];
type RGB = [number, number, number];

const WIDTH = 480;
const HEIGHT = 270;
const TAU = Math.PI * 2;

function randomFrom(seed: number) {
  let n = seed >>> 0;
  return () => {
    n = (n + 0x6d2b79f5) >>> 0;
    let v = Math.imul(n ^ (n >>> 15), n | 1);
    v ^= v + Math.imul(v ^ (v >>> 7), v | 61);
    return ((v ^ (v >>> 14)) >>> 0) / 4294967296;
  };
}

/** Bresenham and scanline fills keep diagonals as hard pixels at every zoom. */
function pixelBrush(ctx: CanvasRenderingContext2D) {
  function rect(color: string, x: number, y: number, w = 1, h = 1) {
    ctx.fillStyle = color;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  }
  function line(color: string, a: Point, b: Point) {
    let x = Math.round(a[0]), y = Math.round(a[1]);
    const endX = Math.round(b[0]), endY = Math.round(b[1]);
    const dx = Math.abs(endX - x), dy = -Math.abs(endY - y);
    const sx = x < endX ? 1 : -1, sy = y < endY ? 1 : -1;
    let error = dx + dy;
    ctx.fillStyle = color;
    while (true) {
      ctx.fillRect(x, y, 1, 1);
      if (x === endX && y === endY) break;
      const twice = 2 * error;
      if (twice >= dy) { error += dy; x += sx; }
      if (twice <= dx) { error += dx; y += sy; }
    }
  }
  function path(color: string, points: Point[]) {
    for (let i = 1; i < points.length; i++) line(color, points[i - 1], points[i]);
  }
  function face(color: string, vertices: Point[]) {
    const ys = vertices.map(v => v[1]);
    const top = Math.ceil(Math.min(...ys)), bottom = Math.ceil(Math.max(...ys));
    ctx.fillStyle = color;
    for (let y = top; y < bottom; y++) {
      const crossings: number[] = [];
      for (let i = 0; i < vertices.length; i++) {
        const a = vertices[i], b = vertices[(i + 1) % vertices.length];
        const scan = y + .5;
        if ((a[1] <= scan && b[1] > scan) || (b[1] <= scan && a[1] > scan)) {
          crossings.push(a[0] + (scan - a[1]) * (b[0] - a[0]) / (b[1] - a[1]));
        }
      }
      crossings.sort((a, b) => a - b);
      for (let i = 1; i < crossings.length; i += 2) {
        const left = Math.ceil(crossings[i - 1] - .5);
        ctx.fillRect(left, y, Math.ceil(crossings[i] - .5) - left, 1);
      }
    }
  }
  return { rect, line, path, face };
}

type Brush = ReturnType<typeof pixelBrush>;

function shade(rgb: RGB, value: number, warm = 0) {
  const r = Math.round(rgb[0] + value + warm * 1.1);
  const g = Math.round(rgb[1] + value + warm * .48);
  const b = Math.round(rgb[2] + value - warm * .28);
  return `rgb(${r},${g},${b})`;
}

// The outer wall rests in a brackish drainage channel. Its glints never cross into the arena.
function water(b: Brush, rng: () => number) {
  b.rect('#0c1316', 0, 0, WIDTH, HEIGHT);
  const ripples = ['#121d20', '#182529', '#273537', '#314041'];
  for (let i = 0; i < 1150; i++) {
    const x = Math.floor(rng() * WIDTH), y = Math.floor(rng() * HEIGHT);
    if (x > 12 && x < 468 && y < 249) continue;
    const length = 1 + Math.floor(rng() * 9);
    const col = ripples[Math.floor(Math.pow(rng(), 2) * ripples.length)];
    b.rect(col, x, y, length);
    if (length > 6) b.rect('#172225', x - 2, y + 1, 4);
  }
}

const floors: Record<string, RGB> = {
  battle: [56, 57, 55], elite: [59, 53, 50], treasure: [61, 56, 48],
  rest: [52, 58, 55], boss: [56, 52, 52],
};

function laySlabs(b: Brush, rng: () => number, stone: RGB, sconces: Point[]) {
  b.rect(shade(stone, -15), 17, 28, 446, 225);
  for (let y = 28, row = 0; y < 252; row++) {
    const height = 12 + Math.floor(rng() * 8);
    let x = 17 - (row % 2 ? 11 : 24) - Math.floor(rng() * 12);
    while (x < 464) {
      const width = 17 + Math.floor(rng() * 21);
      const cx = x + width / 2, cy = y + height / 2;
      const fromWall = Math.min((cx - 17) / 75, (461 - cx) / 77, (cy - 29) / 44, (249 - cy) / 60, 1);
      const brightness = -11 + Math.max(0, fromWall) * 13 + (rng() - .5) * 9;
      const warm = sconces.reduce((best, lamp) => Math.max(best, 21 - Math.hypot((cx - lamp[0]) * .34, (cy - lamp[1]) * .46)), 0);
      const light = (offset: number) => shade(stone, brightness + offset, warm);
      const left = x + 1, right = x + width - 1, upper = y + 1, lower = y + height - 1;
      const bevel = 1 + (rng() < .3 ? 1 : 0);
      b.rect(light(0), left, upper, width - 1, height - 1);
      b.rect(light(4), left + bevel, upper, width - 3 - bevel);
      b.rect(light(2), left, upper + bevel, 1, Math.max(1, height - bevel - 3));
      b.rect(light(-4), right, upper + 1, 1, height - 3);
      b.rect(light(-5), left + 2, lower, Math.max(2, width - 3));
      b.rect(light(-11), left, upper, bevel);
      b.rect(light(-9), right - 1, lower, 2);
      // Subtle grain occurs in small coherent fossil-like clusters, never pure white noise.
      for (let j = 0; j < 2; j++) {
        const tx = left + 3 + Math.floor(rng() * Math.max(2, width - 13));
        const ty = upper + 3 + Math.floor(rng() * Math.max(2, height - 8));
        const run = 2 + Math.floor(rng() * 6);
        b.rect(light(rng() * 6 - 3), tx, ty, run);
        if (rng() < .5) b.rect(light(-2), tx + run, ty - 1, 2);
      }
      if (rng() < .12) {
        const sx = Math.floor(left + width * (.15 + rng() * .45));
        const drift = rng() < .5 ? -1 : 1;
        b.path(light(-8), [[sx, upper], [sx + drift * 2, upper + 2], [sx, upper + 4], [sx + drift * 4, upper + 6]]);
        b.rect(light(4), sx + drift * 4 + 1, upper + 6, 2);
      }
      x += width;
    }
    y += height;
  }
}

/**
 * A 4 × 2 sheet uses its first row for opaque floor variants. Row two can
 * contain transparent salt, cracks and other flat details. The walls and
 * decorations keep the same seed when the artist swaps the floor sheet.
 */
function layTileAtlas(ctx: CanvasRenderingContext2D, atlas: CanvasImageSource, seed: number) {
  const source = atlas as {
    naturalWidth?: number; naturalHeight?: number;
    videoWidth?: number; videoHeight?: number;
    displayWidth?: number; displayHeight?: number;
    width?: number; height?: number;
  };
  const width = source.naturalWidth ?? source.videoWidth ?? source.displayWidth ?? source.width;
  const height = source.naturalHeight ?? source.videoHeight ?? source.displayHeight ?? source.height;
  if (width !== 128 || height !== 64) return;

  const tileSize = 32;
  const rand = randomFrom(seed);
  for (let y = 28; y < 253; y += tileSize) {
    for (let x = 17; x < 463; x += tileSize) {
      const variation = rand();
      const col = variation < .4 ? 0 : variation < .7 ? 1 : variation < .9 ? 2 : 3;
      ctx.drawImage(atlas, col * tileSize, 0, tileSize, tileSize, x, y, tileSize, tileSize);
      if (rand() < .12) {
        const overlay = Math.floor(rand() * 4);
        ctx.drawImage(atlas, overlay * tileSize, tileSize, tileSize, tileSize, x, y, tileSize, tileSize);
      }
    }
  }

  // Pixel bands recreate contact shadows at the foot of the enclosing walls.
  ctx.fillStyle = 'rgba(13,18,17,.07)';
  for (let inset = 0; inset < 12; inset += 3) {
    ctx.fillRect(20, 36, 440, 13 - inset);
    ctx.fillRect(20, 36, 13 - inset, 211);
    ctx.fillRect(446 + inset, 36, 14 - inset, 211);
    ctx.fillRect(20, 236 + inset, 440, 12 - inset);
  }
}

function scribedRing(b: Brush, center: Point, radius: number, squash: number, color: string, segments: number, rng: () => number) {
  const point = (angle: number): Point => [center[0] + Math.cos(angle) * radius, center[1] + Math.sin(angle) * radius * squash];
  for (let i = 0; i < segments; i++) {
    if (rng() < .09) continue; // chipped inscription
    b.line(color, point(i / segments * TAU), point((i + .94) / segments * TAU));
  }
}

function compass(b: Brush, center: Point, radius: number, squash: number, dark: string, light: string) {
  const point = (a: number, dist: number): Point => [center[0] + Math.cos(a) * dist, center[1] + Math.sin(a) * dist * squash];
  for (let i = 0; i < 8; i++) {
    const angle = i / 8 * TAU - Math.PI / 2, length = radius * (i % 2 ? .64 : 1);
    const tip = point(angle, length);
    b.face(dark, [tip, point(angle - .65, radius * .24), center]);
    b.face(light, [tip, center, point(angle + .65, radius * .24)]);
  }
}

function floorSeal(b: Brush, rng: () => number, kind: string, variant: number) {
  const center: Point = [240, 143], squash = .68;
  const metal = kind === 'treasure' ? '#534a39' : kind === 'elite' || kind === 'boss' ? '#4e403a' : '#434541';
  const cut = kind === 'rest' ? '#2d3433' : '#302f2c';
  const r = kind === 'boss' ? 59 : kind === 'rest' ? 29 : 34 + variant * 3;
  scribedRing(b, center, r, squash, cut, 60, rng);
  scribedRing(b, [center[0], center[1] + 1], r, squash, metal, 60, rng);
  scribedRing(b, center, r - 4, squash, cut, 50, rng);
  for (let i = 0; i < 24; i++) {
    if (rng() < .20) continue;
    const a = i / 24 * TAU;
    const point = (rad: number): Point => [center[0] + Math.cos(a) * rad, center[1] + Math.sin(a) * rad * squash];
    b.line(metal, point(r - 3), point(r - (i % 3 ? 4 : 7)));
  }
  if (kind === 'boss' || kind === 'treasure') {
    scribedRing(b, center, r - 11, squash, metal, 42, rng);
    compass(b, center, r - 13, squash, cut, metal);
    // The square nail in the center is reused as the die mark on the Guardian's coin.
    b.rect(cut, 237, 141, 6, 4);
    b.rect(metal, 238, 142, 4, 2);
  } else if (kind === 'rest') {
    for (let row = -1; row <= 1; row++) {
      const y = 142 + row * 4;
      b.path(metal, [[227, y], [230, y - 2], [234, y - 2], [238, y + 1], [242, y + 1], [246, y - 2], [251, y - 2]]);
    }
  } else if (variant === 1 || kind === 'elite') {
    // Anchor sunk into the flagstones; ragged rather than an opaque decal.
    b.path(cut, [[237, 130], [237, 127], [240, 125], [243, 127], [243, 130], [240, 132], [237, 130]]);
    b.rect(metal, 239, 132, 2, 21);
    b.rect(metal, 233, 136, 14);
    b.path(metal, [[226, 143], [229, 150], [236, 153], [240, 156], [244, 153], [251, 150], [254, 143]]);
    b.path(cut, [[226,146],[226,142],[231,144]]);
    b.path(cut, [[249,144],[254,142],[254,146]]);
  } else compass(b, center, r - 7, squash, cut, metal);
}

// Water, silt, cracks and inset timber stay flush with the floor and add age at the room edges.
function tidalScars(b: Brush, rng: () => number, kind: string, variant: number) {
  for (let i = 0; i < 7; i++) {
    const left = i % 2 === 0;
    const x = left ? 30 + rng() * 59 : 449 - rng() * 62;
    const y = 46 + rng() * 181;
    const width = 11 + Math.floor(rng() * (kind === 'rest' ? 26 : 15));
    const alpha = kind === 'rest' ? .74 : .5;
    const wet = `rgba(32,43,41,${alpha})`;
    for (let n = 0; n < 5; n++) {
      const tx = x + Math.floor(rng()*11)-5, ty = y + n;
      const w = Math.round(width * (1 - n * .14));
      b.rect(wet, tx,ty,w,2);
      if (n % 2 === 0) b.rect('rgba(76,83,73,.52)',tx+2,ty+2,3+Math.floor(rng()*6));
    }
    for (let n=0; n<5; n++) b.rect('#3d453e',x+rng()*(width+10)-5,y+8+rng()*2,2+rng()*4);
  }
  for (let i=0; i<4; i++) {
    const right = i % 2, fromTop = i < 2;
    let x = (right ? 333 : 77) + Math.floor(rng()*54);
    let y = fromTop ? 38 : 245;
    const vertical = fromTop ? 1 : -1, drift = right ? -1 : 1;
    for (let j=0; j<9; j++) {
      const nx=x+drift*(Math.floor(rng()*9)-2), ny=y+vertical*(2+Math.floor(rng()*5));
      b.line('#292c2a',[x,y],[nx,ny]);
      if (j % 3 === 1) {
        b.line('#44463f',[x+1,y],[nx+1,ny]);
        b.path('#2c302d', [[nx,ny],[nx-4*drift,ny+vertical*2],[nx-5*drift,ny+vertical*5]]);
        b.rect('#525246',nx+2,ny+2,2);
      }
      x=nx; y=ny;
    }
  }
  // An oblique, broken glimmer directly below the slit window, split by its iron mullions.
  const wx=variant%2===0?63:415, direction=wx<240?1:-1;
  for(let strip=0;strip<3;strip++) {
    const sx=wx-6+strip*5;
    b.face('rgba(115,130,118,.045)', [[sx,39],[sx+3,39],[sx+direction*27+5,84],[sx+direction*27,84]]);
    b.face('rgba(127,137,121,.035)', [[sx+direction*10,57],[sx+direction*10+3,57],[sx+direction*20+5,74],[sx+direction*20,74]]);
  }
  // Small salt blooms grow in colonies along mortar lines, with a few polished shell fragments.
  for(let i=0;i<11;i++) {
    const x=(i%2 ? 367 : 31)+rng()*57, y=43+rng()*193;
    for(let n=0;n<13;n++) {
      const tx=x+rng()*16, ty=y+rng()*5;
      b.rect(n%4===0?'#525448':'#40463d',tx,ty,1+rng()*2);
      if(n%6===0)b.rect('#343c36',tx-1,ty+1,3);
    }
  }
}

function timberInlay(b: Brush, rng: () => number, x: number, y: number, w: number, h: number) {
  b.rect('#2d2d27',x-1,y-1,w+2,h+2);
  for(let row=0;row<h;row+=4) {
    const tone=[51,47,39] as RGB;
    b.rect(shade(tone,rng()*8),x,y+row,w,4);
    b.rect('#444236',x+1,y+row,w-2);
    b.rect('#2c3029',x,y+row+3,w);
    for(let i=0;i<4;i++) b.rect('#4a4539',x+2+rng()*(w-10),y+row+1,3+rng()*4);
  }
  for(const ox of [2,w-5]) {
    b.rect('#363931',x+ox,y,3,h);
    b.rect('#202722',x+ox+2,y,1,h);
    for(let oy=1;oy<h;oy+=8) b.rect('#71674e',x+ox,y+oy);
  }
}

function ornamentalField(b: Brush, rng: () => number, kind: string, variant: number) {
  if(kind==='treasure') {
    timberInlay(b,rng,41,86,40,32); timberInlay(b,rng,398,174,40,28);
    timberInlay(b,rng,96,205,26,16);
  } else if(kind==='boss' || kind==='elite') {
    const radius=kind==='boss' ? 90 : 73;
    for(let i=0;i<8;i++) {
      const angle=TAU*(i+.5)/8, start=kind==='boss'?65:47;
      const to=(r:number):Point=>[240+Math.cos(angle)*r,143+Math.sin(angle)*r*.68];
      const end=to(radius);
      b.line('rgba(46,41,38,.74)',to(start),end);
      b.path('#51463c',[[end[0]-3,end[1]],[end[0],end[1]-2],[end[0]+3,end[1]],[end[0],end[1]+2],[end[0]-3,end[1]]]);
    }
  } else if(variant===2) {
    timberInlay(b,rng,45,193,28,16);
  }
  // Flat corner keystones with a clipped, tarnished brass rim.
  for(const x of [30,448]) for(const y of [45,238]) {
    const dx=x<240?1:-1, dy=y<140?1:-1;
    b.path('#4c493b',[[x+20*dx,y],[x+10*dx,y],[x,y+10*dy],[x,y+18*dy]]);
    b.path('#323831',[[x+17*dx,y+3*dy],[x+11*dx,y+3*dy],[x+3*dx,y+11*dy],[x+3*dx,y+15*dy]]);
    b.rect('#6a6047',x+2*dx,y+2*dy,2); b.rect('#262c27',x+2*dx,y+2*dy+1,2);
  }
}

function margins(b: Brush, rng: () => number, kind: string) {
  // Continuous iron edging gives a reliable reading of the walkable bounds.
  for (const x of [22, 455]) {
    b.rect('#2a2b28', x, 37, 2, 208);
    for (let y = 44; y < 245; y += 14) {
      if (rng() < .18) continue;
      b.rect('#45423a', x, y, 1, 7);
      b.rect('#5c5646', x, y, 2);
    }
  }
  for (const y of [38, 245]) {
    b.rect('#2a2c28', 25, y, 430);
    for (let x = 30; x < 449; x += 14) {
      if (Math.abs(x - 240) < 23 || rng() < .16) continue;
      b.rect('#44423a', x, y + 1, 7);
    }
  }
  // The drain grates are flush with the floor.
  const drains = kind === 'treasure' ? [64, 404] : kind === 'boss' ? [52, 409] : [51, 395];
  for (let i = 0; i < drains.length; i++) {
    const x = drains[i], y = 55 + (i % 2 ? 132 : 0) + Math.floor(rng() * 20);
    b.rect('#2a302e', x, y, 18, 8);
    b.rect('#484a42', x, y + 7, 18);
    for (let j = 2; j < 17; j += 3) { b.rect('#191e1e', x + j, y + 2, 1, 4); b.rect('#373b37', x + j + 1, y + 2, 1, 4); }
    b.rect('#545347', x + 1, y + 1);
  }
}

function block(b: Brush, rng: () => number, x: number, y: number, w: number, h: number, tone: number) {
  const rock: RGB = [54, 52, 46];
  b.rect('#171a19', x, y, w, h);
  b.rect(shade(rock, tone), x, y, w - 1, h - 2);
  b.rect(shade(rock, tone + 11), x + 1, y, w - 3);
  b.rect(shade(rock, tone + 4), x, y + 1, 1, h - 4);
  b.rect(shade(rock, tone - 6), x + w - 2, y + 1, 1, h - 3);
  b.rect(shade(rock, tone - 9), x + 1, y + h - 3, w - 2);
  if (w > 8 && rng() < .72) {
    const tx = x + 2 + Math.floor(rng() * (w - 7));
    b.rect(shade(rock, tone - 4), tx, y + 3, 2 + Math.floor(rng() * 3));
    if (rng() < .32) b.rect(shade(rock, tone - 8), tx + 2, y + 4, 2);
  }
}

function banner(b: Brush, x: number, variant: number) {
  b.rect('#151818', x - 6, 6, 15, 3);
  b.face('#1c1919', [[x-5,8],[x+8,8],[x+8,29],[x+5,27],[x+3,31],[x,26],[x-3,28],[x-5,26]]);
  b.face('#5d3c33', [[x-6,7],[x+6,7],[x+6,27],[x+3,25],[x+1,29],[x-1,24],[x-4,26],[x-6,24]]);
  b.rect('#4c322c', x - 5, 8, 3, 16);
  b.rect('#704a3a', x + 3, 8, 1, 17);
  b.rect('#80725b', x - 7, 6, 15);
  b.rect('#4c4439', x - 7, 7, 15);
  const cloth = '#8e7961';
  b.path(cloth, [[x-2,14],[x,12],[x+2,14],[x,16],[x-2,14]]);
  if (variant % 2) { b.rect(cloth, x, 16, 1, 4); b.rect(cloth, x - 2, 17, 5); }
}

function chain(b: Brush, from: number, to: number, y: number, sag: number) {
  for (let x = from; x < to; x += 4) {
    const t = (x - from) / (to - from);
    const h = y + Math.round(sag * Math.sin(t * Math.PI));
    b.rect('#141615', x, h + 1, 4, 2);
    if (((x - from) / 4) % 2) { b.rect('#5a5242', x, h, 4); b.rect('#514c40', x, h + 2, 3); }
    else b.rect('#77705b', x + 1, h, 2, 2);
  }
}

function wallWindow(b: Brush, x: number, lit: boolean) {
  b.face('#171d1d', [[x-8,27],[x-8,14],[x-6,10],[x,6],[x+6,10],[x+8,14],[x+8,27]]);
  b.path('#67604d', [[x-8,22],[x-8,13],[x-5,9],[x,6],[x+5,9]]);
  b.face(lit ? '#344649' : '#202d30', [[x-5,26],[x-5,15],[x-3,12],[x,10],[x+4,13],[x+5,15],[x+5,26]]);
  b.rect(lit ? '#647473' : '#3d4e4c', x-3, 16, 1, 7);
  b.rect('#171c1c', x-1, 10, 2, 17);
  b.rect('#171c1c', x-5, 18, 10);
  b.rect('#312e27', x-9, 27, 18, 3);
  b.rect('#756c56', x-8, 27, 16);
}

function gate(b: Brush, rng: () => number, kind: string) {
  // Only the masonry is painted. The movable door and its clearance signal are dynamic sprites.
  const cx = 240, cy = 26;
  b.rect('#121615', 216, 22, 49, 15);
  const archPoints: Point[] = [[220,35],[220,22],[222,14],[226,8],[231,5],[240,2],[249,5],[254,8],[258,14],[260,22],[260,35]];
  b.face('#101617', archPoints);
  for (let i = 0; i < 11; i++) {
    const a = Math.PI + i * Math.PI / 11, z = a + Math.PI / 11 - .018;
    const point = (theta: number, rx: number, ry: number): Point => [cx + Math.cos(theta)*rx, cy + Math.sin(theta)*ry];
    const v: Point[] = [point(a, 24, 25), point(z, 24, 25), point(z, 16, 19), point(a, 16, 19)];
    b.face(shade([69,66,55], rng() * 13 - 6 + (i > 6 ? -5 : 0)), v);
    b.line('#8b7d63', v[0], v[1]);
    b.line('#222723', v[2], v[3]);
    b.line('#36362e', v[1], v[2]);
  }
  for (const x of [216, 257]) {
    block(b,rng,x,25,8,6,5); block(b,rng,x,31,8,6,2);
    b.rect('#79705a', x-1,36,10);
    b.rect('#252823', x-1,37,10);
  }
  b.face('#8c7b59', [[237,0],[243,0],[242,8],[240,10],[238,8]]);
  b.rect('#b2a079', 239,1,2,3);
  if (kind === 'boss') b.rect('#aa693e', 239,3,2,2);
  b.rect('#1e2523', 225, 33, 31, 4);
  b.rect('#535347', 222, 37, 36);
  b.rect('#282b26', 222, 38, 36);
  b.rect('#605d4d', 220, 39, 39);
}

function northWall(b: Brush, rng: () => number, kind: string, variant: number) {
  b.rect('#1a1d1b', 8, 0, 464, 36);
  for (let row = 0; row < 4; row++) {
    const y = row * 9 - 2;
    for (let x = 8 - row % 2 * 13; x < 473;) {
      const size = 16 + Math.floor(rng() * 14);
      block(b, rng, x, y, size, 10, rng() * 12 - 14 + row * 1.4);
      x += size;
    }
  }
  b.rect('#1b201d', 12, 30, 456, 7);
  for (let x = 14; x < 466; x += 23) block(b, rng, x, 30, 23, 7, -1 + rng() * 4);
  b.rect('#232823', 15, 36, 450);
  b.rect('#31342e', 18, 37, 445);
  for (const x of [17,103,185,288,370,455]) {
    b.rect('#252722', x-5, 0, 12, 34);
    for (let y = -3; y < 27; y += 10) block(b,rng,x-5,y,11,10,1+rng()*6);
    block(b,rng,x-7,26,15,6,7); block(b,rng,x-8,32,17,5,3);
  }
  wallWindow(b, 63, variant % 2 === 0); wallWindow(b, 415, variant % 2 === 1);
  chain(b, 104, 181, 2, 8); chain(b, 295, 369, 3, 9);
  banner(b, 147, variant); banner(b, 332, variant);
  gate(b,rng,kind);
}

// Heraldry is fixed to the rear wall, outside the playable floor.
function wallHeraldry(b: Brush, kind: string) {
  if (kind === 'battle') return;
  for (const x of [120, 357]) {
    const iron = '#222621', relief = '#71634c';
    if (kind === 'elite') {
      // Shield mounts flank the watch room.
      b.face(iron, [[x-5,12],[x-2,11],[x,9],[x+2,11],[x+5,12],[x+4,21],[x,25],[x-4,21]]);
      b.path(relief, [[x-4,13],[x,11],[x+4,13],[x+3,20],[x,23],[x-3,20],[x-4,13]]);
      b.line('#514e43', [x,13], [x,21]); b.rect('#85735b',x-1,15,3);
    } else if (kind === 'treasure') {
      // Coils of old rope and hanging iron hook in the customs store.
      for (let i = 0; i < 3; i++) {
        const y = 14 + i*2;
        b.path('#63543e', [[x-5,y-1],[x-4,y+2],[x-2,y+4],[x+2,y+4],[x+4,y+2],[x+4,y-1]]);
        b.rect('#867052', x-4, y, 1, 2);
      }
      b.line(iron,[x+4,13],[x+5,23]);
      b.path(relief,[[x+5,23],[x+5,25],[x+3,26],[x+2,25]]);
    } else if (kind === 'rest') {
      // A wick inside a vented copper votive.
      b.rect(iron,x-3,20,7,5);
      b.path('#625f4b',[[x-3,21],[x-2,16],[x,14],[x+2,16],[x+3,21]]);
      b.rect('#544c3a',x-2,19,5,4); b.rect('#a58d5a',x,16,1,5);
      b.rect(relief,x-4,23,9); b.rect('#36392e',x-2,25,5);
    } else if (kind === 'boss') {
      // Black-painted crown on the Guardian's split sail.
      b.face('#251f20',[[x-8,8],[x+8,8],[x+8,28],[x+5,27],[x+3,31],[x,27],[x-4,30],[x-8,26]]);
      b.rect('#554738',x-9,7,19); b.rect('#867154',x-8,7,5);
      b.rect('#403036',x-7,9,2,15); b.rect('#38292c',x+4,9,2,16);
      b.path(relief,[[x-4,16],[x-3,20],[x+3,20],[x+4,16],[x+2,18],[x,15],[x-2,18],[x-4,16]]);
      b.rect('#8b7350',x-2,21,5);
    }
  }
}

function sideWalls(b: Brush, rng: () => number) {
  for (let s = 0; s < 2; s++) {
    const x = s ? 460 : 8;
    b.rect('#121918', x-2, 34, 16, 215);
    for (let y = 38; y < 250;) {
      const h = Math.min(13 + Math.floor(rng() * 11), 252 - y);
      if (h < 5) break;
      block(b, rng, x, y, 12, h, -3 + rng() * 7);
      b.rect('#353831', s ? x : x + 10, y + 2, 2, h - 4);
      b.rect('#555347', s ? x : x+10, y+2, 1, h-5);
      y += h;
    }
    for (const y of [39, 112, 183, 241]) {
      const bx = s ? x - 1 : x - 2;
      block(b, rng, bx, y, 16, 6, 0);
      b.rect('#151c1b', s ? x + 13 : x - 4, y + 2, 2, 6);
    }
  }
  for (const segment of [[6,213],[267,474]]) {
    b.rect('#141c1b', segment[0], 248, segment[1]-segment[0], 10);
    for (let x = segment[0]; x < segment[1]; x += 22) {
      const w = Math.min(22, segment[1] - x);
      if (w > 3) block(b,rng,x,248,w,8,rng() * 6 - 4);
    }
    b.rect('#131b1b', segment[0],255,segment[1]-segment[0],2);
  }
  // Open landing descends toward the player's point of entry.
  for (let i = 0; i < 5; i++) {
    const x = 216 - i * 2, y = 247 + i * 4, w = 48 + i * 4;
    b.rect(shade([54,53,46],-i*3),x,y,w,4);
    b.rect(shade([89,83,65],-i*5),x,y,w);
    b.rect('#252925', x,y+3,w);
    b.rect('#343630',x+w/2+(i%2 ? -6 : 9),y,1,3);
  }
}

function brazier(b: Brush, x: number, y: number, left: boolean, rng: () => number) {
  const d = left ? 1 : -1;
  // Dithered amber spill does not brighten the walkable silhouette or cover an attack tell.
  for (let i = 0; i < 46; i++) {
    const dx = Math.floor(rng()*21)-8, dy = Math.floor(rng()*24)-12;
    if (Math.abs(dx) + Math.abs(dy) > 17) continue;
    b.rect(`rgba(133,91,47,${.08+rng()*.08})`,x+dx*d,y+dy,2,1);
  }
  b.rect('#191b18',x-4,y+4,8,5);
  b.rect('#443b2d',x-3,y+6,6,3);
  b.rect('#807055',x-2,y+7,2,2);
  b.face('#392c21', [[x-5,y],[x+5,y],[x+4,y+4],[x+2,y+7],[x-2,y+7],[x-4,y+4]]);
  b.face('#a0522a', [[x-3,y+1],[x-4,y-3],[x-2,y-4],[x-2,y-7],[x,y-9],[x,y-4],[x+2,y-6],[x+3,y-3],[x+4,y],[x+2,y+2]]);
  b.face('#e49a4e', [[x-3,y],[x-1,y-3],[x-1,y-6],[x+1,y-4],[x+1,y-1],[x+3,y-3],[x+2,y+1]]);
  b.rect('#f5d68a', x-1,y-2,2,3);
  b.rect('#866745',x-5,y+2,10); b.rect('#a98450',x-4,y+2,4);
  for (const offset of [-3,0,3]) b.rect('#29271f',x+offset,y+2,1,3);
  b.rect('#8f6941',x,y-11); b.rect('#70563a',x+2*d,y-13);
}

/** Create once per room. The scene owns and reuses the returned bitmap for every frame. */
export function makeFloor(
  kind: string, seed: number, depth: number, tileImage?: CanvasImageSource,
): HTMLCanvasElement {
  const floor = document.createElement('canvas');
  floor.width = WIDTH; floor.height = HEIGHT;
  const ctx = floor.getContext('2d');
  if (!ctx) return floor;
  ctx.imageSmoothingEnabled = false;
  const b = pixelBrush(ctx);
  const rng = randomFrom(seed ^ Math.imul(depth + 1, 89821));
  const variant = Math.floor(rng() * 3);
  const sconces: Point[] = [[13,73 + variant * 6],[466,83 - variant * 4],[13,200 - variant * 5],[466,186 + variant * 6]];
  water(b,rng);
  ctx.save(); ctx.beginPath(); ctx.rect(17,28,446,225); ctx.clip();
  laySlabs(b,rng,floors[kind] ?? floors.battle,sconces);
  if (tileImage) layTileAtlas(ctx, tileImage, seed ^ Math.imul(depth + 1, 270527));
  tidalScars(b,rng,kind,variant);
  ornamentalField(b,rng,kind,variant);
  floorSeal(b,rng,kind,variant);
  margins(b,rng,kind);
  ctx.restore();
  sideWalls(b,rng); northWall(b,rng,kind,variant);
  wallHeraldry(b,kind);
  for (const [x,y] of sconces) brazier(b,x,y,x<100,rng);
  return floor;
}
