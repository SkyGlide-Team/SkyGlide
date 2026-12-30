'use strict';
// Small, dependency-free file writers and independent readers for verification.
const zlib = require('node:zlib');

const CRC = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
function crc32(buf) { let c = 0xFFFFFFFF; for (const b of buf) c = CRC[(c ^ b) & 0xFF] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; }

const WIDTH = 800, HEIGHT = 600;
const RED = [214, 32, 72], WHITE = [255, 255, 255];
function chunk(type, data) {
  const head = Buffer.alloc(4); head.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(body));
  return Buffer.concat([head, body, crc]);
}
const inside = (px, py) => {
  const x = (px - WIDTH / 2) / 210, y = (HEIGHT / 2 - 20 - py) / 210;
  return (x * x + y * y - 1) ** 3 - x * x * y * y * y <= 0;
};
/** A real 8-bit RGB PNG of a filled heart, anti-aliased with 3x3 samples. */
function heartPng() {
  const raw = Buffer.alloc((WIDTH * 3 + 1) * HEIGHT);
  for (let y = 0; y < HEIGHT; y++) for (let x = 0; x < WIDTH; x++) {
    let n = 0;
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) if (inside(x + (i + 0.5) / 3, y + (j + 0.5) / 3)) n++;
    const at = y * (WIDTH * 3 + 1) + 1 + x * 3;
    for (let c = 0; c < 3; c++) raw[at + c] = Math.round(WHITE[c] + (RED[c] - WHITE[c]) * n / 9);
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(WIDTH, 0); ihdr.writeUInt32BE(HEIGHT, 4); ihdr[8] = 8; ihdr[9] = 2;
  return Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), chunk('IHDR', ihdr), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}
/** Reads back the PNG written above and samples it. */
function inspectHeartPng(png) {
  if (png.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a') return { ok: false };
  const width = png.readUInt32BE(16), height = png.readUInt32BE(20);
  const data = [];
  for (let at = 8; at < png.length;) {
    const size = png.readUInt32BE(at), type = png.toString('ascii', at + 4, at + 8);
    if (type === 'IDAT') data.push(png.subarray(at + 8, at + 8 + size));
    at += 12 + size;
  }
  const raw = zlib.inflateSync(Buffer.concat(data));
  const pixel = (x, y) => [...raw.subarray(y * (width * 3 + 1) + 1 + x * 3, y * (width * 3 + 1) + 4 + x * 3)];
  const center = pixel(width >> 1, height >> 1), corner = pixel(2, 2);
  return { ok: width === WIDTH && height === HEIGHT && center.join() === RED.join() && corner.join() === WHITE.join(), width, height, center, corner };
}

/** Paragraph texts of a .docx, read straight from the zip. */
function docxParagraphs(zip) {
  let eocd = zip.length - 22;
  while (eocd >= 0 && zip.readUInt32LE(eocd) !== 0x06054b50) eocd--;
  if (eocd < 0) throw new Error('not a zip file');
  let at = zip.readUInt32LE(eocd + 16);
  for (let i = zip.readUInt16LE(eocd + 10); i > 0; i--) {
    const method = zip.readUInt16LE(at + 10), size = zip.readUInt32LE(at + 20), nameLen = zip.readUInt16LE(at + 28);
    const name = zip.toString('utf8', at + 46, at + 46 + nameLen), local = zip.readUInt32LE(at + 42);
    if (name === 'word/document.xml') {
      const start = local + 30 + zip.readUInt16LE(local + 26) + zip.readUInt16LE(local + 28);
      const body = zip.subarray(start, start + size);
      const xml = (method === 8 ? zlib.inflateRawSync(body) : body).toString('utf8');
      const unescape = (s) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'")
        .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&amp;/g, '&');
      // An empty <w:p/> is matched first, so tags such as <w:bidi/> inside a paragraph do not end it.
      return (xml.match(/<w:p(?:\s[^>]*)?\/>|<w:p(?:\s[^>]*)?>[\s\S]*?<\/w:p>/g) || []).map((p) =>
        unescape([...p.matchAll(/<w:t(?:\s[^>]*)?>([^<]*)<\/w:t>|<w:tab\/>/g)].map((m) => (m[1] === undefined ? '\t' : m[1])).join('')));
    }
    at += 46 + nameLen + zip.readUInt16LE(at + 30) + zip.readUInt16LE(at + 32);
  }
  throw new Error('no document.xml');
}

module.exports = { heartPng, inspectHeartPng, docxParagraphs };
