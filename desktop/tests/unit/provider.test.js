'use strict';
// The exact requests that would go to a provider, without sending any.
const test = require('node:test');
const assert = require('node:assert/strict');
const KEYS = ['GEMINI_API_KEY', 'OPENAI_API_KEY', 'SKYGLIDE_OPENAI_BASE_URL', 'SKYGLIDE_AGENT_MODEL'];
for (const k of KEYS) delete process.env[k];
const providers = require('../../src/main/providers');

async function capture(env, replies, options = {}) {
  Object.assign(process.env, env);
  const sent = [], real = global.fetch;
  global.fetch = async (url, o) => { sent.push({ url, headers: o.headers, body: JSON.parse(o.body) }); const r = replies.shift(); return { ok: r.status === 200, status: r.status, json: async () => r.body }; };
  try { return { out: await providers.think({ system: 'S', user: 'U', image: 'QUJD', ...options }), sent }; } catch (e) { return { error: e.code, sent }; } finally { global.fetch = real; for (const k of KEYS) delete process.env[k]; }
}
const gemini = { status: 200, body: { candidates: [{ content: { parts: [{ text: '{"a":1}' }] } }] } };

test('Gemini gets the picture, the JSON mode and the key in a header only', async () => {
  const { out, sent } = await capture({ GEMINI_API_KEY: 'secret-key' }, [gemini]);
  assert.equal(out, '{"a":1}');
  assert.match(sent[0].url, /models\/gemini-3\.5-flash:generateContent$/);
  assert.deepEqual(sent[0].body.contents[0].parts, [{ inlineData: { mimeType: 'image/jpeg', data: 'QUJD' } }, { text: 'U' }]);
  assert.equal(sent[0].body.generationConfig.responseMimeType, 'application/json');
  assert.doesNotMatch(sent[0].url + JSON.stringify(sent[0].body), /secret-key/);
});
test('a model without the reasoning setting is asked again without it', async () => {
  const { out, sent } = await capture({ GEMINI_API_KEY: 'k' }, [{ status: 400 }, gemini]);
  assert.ok(out);
  assert.equal(sent[1].body.generationConfig.thinkingConfig, undefined);
});
test('an OpenAI-compatible server on this computer works without a key', async () => {
  const { out, sent } = await capture({ SKYGLIDE_OPENAI_BASE_URL: 'http://127.0.0.1:1/v1/', SKYGLIDE_AGENT_MODEL: 'local' }, [{ status: 200, body: { choices: [{ message: { content: '{}' } }] } }], { image: undefined });
  assert.equal(out, '{}');
  assert.equal(sent[0].url, 'http://127.0.0.1:1/v1/chat/completions');
  assert.equal(sent[0].headers.authorization, undefined);
  assert.equal(sent[0].body.messages[1].content.length, 1);
});
test('a refused key and a used-up quota are told apart', async () => {
  assert.equal((await capture({ GEMINI_API_KEY: 'k' }, [{ status: 403 }])).error, 'live_access');
  assert.equal((await capture({ GEMINI_API_KEY: 'k' }, [{ status: 429 }, { status: 429 }, { status: 429 }])).error, 'live_quota');
  assert.equal((await capture({}, [])).error, 'no_provider');
});
