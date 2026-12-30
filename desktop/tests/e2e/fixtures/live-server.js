'use strict';
// A stand-in for Gemini on this computer: a minimal WebSocket server plus the two HTTP calls the app makes.
// It proves how the app behaves around a connection. It is not evidence that Gemini itself works.
const http = require('node:http');
const crypto = require('node:crypto');

async function liveServer() {
  const x = { mode: 'answer', model: 200, connections: 0, audio: 0, loud: 0, events: [], thinks: [], think: () => ({}), socket: null };
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (d) => { body += d; }).on('end', () => {
      if (req.method === 'GET') { res.statusCode = x.model; res.end(JSON.stringify(x.model === 200 ? {} : { error: { status: x.model === 403 ? 'PERMISSION_DENIED' : 'X' } })); return; }
      const user = JSON.parse(body).contents[0].parts.map((p) => p.text || '').join('');
      x.thinks.push(user);
      res.end(JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify(x.think(user, x.thinks.length)) }] } }] }));
    });
  });
  server.on('upgrade', (req, socket) => {
    x.connections++;
    if (x.mode === 'refuse') { socket.end('HTTP/1.1 403 Forbidden\r\n\r\n'); return; }
    const accept = crypto.createHash('sha1').update(`${req.headers['sec-websocket-key']}258EAFA5-E914-47DA-95CA-C5AB0DC85B11`).digest('base64');
    socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
    x.socket = socket;
    let buf = Buffer.alloc(0);
    socket.on('error', () => {});
    socket.on('data', (d) => {
      buf = Buffer.concat([buf, d]);
      while (buf.length >= 6) {
        let n = buf[1] & 127, at = 2;
        if (n === 126) { n = buf.readUInt16BE(2); at = 4; } else if (n === 127) { n = Number(buf.readBigUInt64BE(2)); at = 10; }
        if (buf.length < at + 4 + n) return;
        const op = buf[0] & 15, mask = buf.subarray(at, at + 4), data = Buffer.from(buf.subarray(at + 4, at + 4 + n)).map((v, i) => v ^ mask[i & 3]);
        buf = buf.subarray(at + 4 + n);
        if (op === 8) { socket.end(); return; }
        if (op !== 1) continue;
        const event = JSON.parse(data.toString('utf8'));
        if (event.event_type === 'input.audio.append') { x.audio++; if (Buffer.from(event.data, 'base64').some((v) => v)) x.loud++; continue; }
        x.events.push(event);
        if (event.event_type === 'interaction.create' && x.mode === 'answer') x.send({ event_type: 'interaction.created', interaction_id: 'test' });
      }
    });
  });
  x.send = (o) => {
    const data = Buffer.from(JSON.stringify(o)), head = data.length < 126 ? Buffer.from([0x81, data.length]) : data.length < 65536 ? Buffer.from([0x81, 126, data.length >> 8, data.length & 255]) : (() => { const h = Buffer.alloc(10); h[0] = 0x81; h[1] = 127; h.writeBigUInt64BE(BigInt(data.length), 2); return h; })();
    x.socket.write(Buffer.concat([head, data]));
  };
  x.transcript = (source, text) => { const transcript_id = crypto.randomUUID(); x.send({ event_type: 'output.transcript.start', transcript_id, source }); x.send({ event_type: 'output.transcript.delta', transcript_id, source, transcription_type: 'final', text }); x.send({ event_type: 'output.transcript.stop', transcript_id }); };
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  x.url = `http://127.0.0.1:${server.address().port}`;
  x.close = () => { x.socket?.destroy(); server.closeAllConnections(); server.close(); };
  return x;
}
module.exports = { liveServer };
