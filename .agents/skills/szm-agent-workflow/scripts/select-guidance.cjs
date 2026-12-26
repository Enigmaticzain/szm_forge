// Repository-local, read-only guidance suggestions. No model calls, external
// services, config changes, hooks, auto-injection or source-tree scans.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { buildRetrievalIndex, searchRetrieval } = require('./vendor/context-retrieval.cjs');
const ROOT = path.resolve(__dirname, '../../../..');
const CATALOG = path.join(__dirname, '../catalog.json');
const MAX_CATALOG_BYTES = 128 * 1024;
const MAX_QUERY = 4000;
const MAX_ENTRIES = 128;
const DEFAULT_BUDGET = 24000;
const ALLOWED_PATH = /^\.(?:agents|claude)\/skills\/[a-z0-9-]+\/(?:[a-zA-Z0-9_.-]+\/)*[a-zA-Z0-9_.-]+\.md$/;

function validateCatalog(catalog) {
  if (!catalog || catalog.schema_version !== 1 || !Array.isArray(catalog.entries) ||
      !catalog.entries.length || catalog.entries.length > MAX_ENTRIES) throw new Error('Invalid bounded catalog.');
  const ids = new Set(), paths = new Set();
  for (const entry of catalog.entries) {
    if (!entry || typeof entry.name !== 'string' || !/^[a-z0-9-]{1,100}$/.test(entry.name) ||
        entry.id !== 'skill:' + entry.name || ids.has(entry.id) ||
        typeof entry.description !== 'string' || entry.description.length < 1 || entry.description.length > 512 ||
        !Array.isArray(entry.triggers) || entry.triggers.length > 32 ||
        entry.triggers.some(t => typeof t !== 'string' || !t.length || t.length > 64) ||
        typeof entry.ownerModuleId !== 'string' || entry.ownerModuleId.length > 100 ||
        typeof entry.packId !== 'string' || entry.packId.length > 100 ||
        !['canonical','reference'].includes(entry.kind) ||
        typeof entry.path !== 'string' || !ALLOWED_PATH.test(entry.path) ||
        entry.path.split('/').some(part => part === '..' || part === '.') || paths.has(entry.path) ||
        Object.hasOwn(entry,'dense')) throw new Error('Invalid or duplicate catalog entry.');
    if (entry.kind === 'reference' && !entry.path.startsWith('.agents/skills/szm-agent-workflow/references/upstream/')) throw new Error('Reference must be in the local reference shelf.');
    ids.add(entry.id); paths.add(entry.path);
  }
  return catalog.entries;
}

function loadCatalog() {
  const stat=fs.lstatSync(CATALOG);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > MAX_CATALOG_BYTES) throw new Error('Invalid local catalog file.');
  return JSON.parse(fs.readFileSync(CATALOG,'utf8'));
}

function fileSize(root, rel) {
  // Do not follow symlink escapes or report sizes for nonregular files.
  const full=path.join(root,rel);
  try {
    const rootReal=fs.realpathSync(root);
    const fileReal=fs.realpathSync(full);
    const stat=fs.lstatSync(full);
    const within=path.relative(rootReal,fileReal);
    if (!stat.isFile() || stat.isSymbolicLink() || !within || within==='..' ||
        within.startsWith('..'+path.sep) || path.isAbsolute(within)) return null;
    return stat.size;
  } catch { return null; }
}

function recommend(query, catalog, options={}) {
  if (typeof query!=='string' || !query.trim() || query.length>MAX_QUERY) throw new Error('Provide a nonempty sanitized task query (max 4000 characters).');
  const { limit=3, budgetBytes=DEFAULT_BUDGET, root=ROOT }=options;
  if (!Number.isSafeInteger(limit) || limit<1 || limit>5 ||
      !Number.isSafeInteger(budgetBytes) || budgetBytes<1024 || budgetBytes>65536)
    throw new Error('Limit must be 1–5 and budget-bytes 1024–65536.');
  const entries=validateCatalog(catalog);
  const lookup=new Map(entries.map(e=>[e.id,e]));
  const ranked=searchRetrieval(buildRetrievalIndex(entries),query,{limit:Math.min(entries.length,20)});
  // Suggestions, not auto-admission. A full name or two meaningful matching
  // terms is sufficient; high cosine alone can collide with unrelated terms.
  const eligible=ranked.filter(r=>r.exact || r.anchorTerms.length>=2 ||
    (r.anchorTerms.length>=1 && r.matchedTerms.length>=2) ||
    (r.anchorTerms.length>=1 && r.dense>=0.58));
  let remaining=budgetBytes;
  const suggestions=eligible.slice(0,limit).map(r=>{
    const e=lookup.get(r.id);
    const size=fileSize(root,e.path);
    const mode=size===null?'unavailable':size<=remaining?'read-if-relevant':'section-only';
    if(mode==='read-if-relevant') remaining-=size;
    return {name:e.name,path:e.path,kind:e.kind,reason:r.exact?'explicit name match':'lexical/morphology suggestion',
      matched_terms:r.anchorTerms,score:r.score,body_bytes:size,read_mode:mode};
  });
  return {
    status:suggestions.length?'suggestions':'no-match', catalog_entries:entries.length,
    advisory_full_body_bytes:budgetBytes, remaining_advisory_bytes:remaining,
    suggestions, limitations:[
      'Ranked suggestions only; no file bodies were opened and no skill was activated.',
      'Byte lengths are advisory disk sizes, not tokens, live provider context or measured savings.',
      'Existing AGENTS.md, assigned brief, contracts and required tests always take precedence.',
      'Lexical ranking is not semantic reasoning and cannot prove task applicability.'
    ]
  };
}

function main(argv) {
  if (argv.length===1&&argv[0]==='--help') {
    console.log('Usage: node select-guidance.cjs --query "sanitized task" [--limit 1-5] [--budget-bytes 1024-65536]');
    return;
  }
  const options={}; let query;
  const seen=new Set();
  while(argv.length) {
    const flag=argv.shift();
    if (!['--query','--limit','--budget-bytes'].includes(flag)||seen.has(flag)||!argv.length) throw new Error('Unknown, repeated or incomplete option.');
    seen.add(flag);
    const value=argv.shift();
    if(flag==='--query') query=value;
    else {
      if (!/^[0-9]+$/.test(value)) throw new Error('Numeric option requires an integer.');
      options[flag==='--limit'?'limit':'budgetBytes']=Number(value);
    }
  }
  const result=recommend(query,loadCatalog(),options);
  console.log(JSON.stringify(result,null,2));
}
if (require.main===module) {
  try { main(process.argv.slice(2)); }
  catch(error) {
    // Never echo arbitrary paths, input contents, or exception stack traces.
    console.log(JSON.stringify({status:'invalid-or-unavailable',reason:'Invalid options or local catalog; consult --help.'}));
    process.exitCode=1;
  }
}
module.exports={recommend,validateCatalog,loadCatalog,fileSize};
