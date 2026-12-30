'use strict';
const { Session } = require('./harness');
const scenarios = {
  practice: require('./practice'), chrome: require('./chrome'), voice: require('./voice'), live: require('./live'), 'live-open': require('./live-open'), 'live-stream': require('./live-stream'),independence: require('./independence'), brand: require('./brand'), island: require('./island'), glass: require('./glass'),'live-search': require('./live-search'),
  agent: require('./agent'), 'excel-skill': require('./excel-skill'), conversation: require('./conversation'), 'live-agent': require('./live-agent'), 'live-skill': require('./live-skill'),
  excel: (s) => require('./excel')(s, 'exceljs'), 'excel-native': (s) => require('./excel')(s, 'excel')
};

(async () => {
  const names = process.argv.slice(2);
  if (!names.length || names.some((n) => !scenarios[n])) { console.error(`usage: run.js ${Object.keys(scenarios).join(' | ')}`); process.exit(2); }
  let failed = 0;
  for (const name of names) {
    console.log(`\n${name}`);
    const s = new Session(name);
    let error = null;
    try { await scenarios[name](s); } catch (e) { error = e; failed++; console.error(`  FAIL ${e.stack}`); }
    await s.finish(error);
    console.log(`  ${error ? 'FAILED' : 'passed'} · evidence: ${s.out}`);
  }
  process.exit(failed ? 1 : 0);
})();
