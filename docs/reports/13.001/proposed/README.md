# 13.001 · Proposed out-of-scope change (for the integrator)

## What

`new ui/src/store/ProjectContext.tsx` is outside this assignment's declared write
scope (`new ui/src/offline/projectPersistence.ts` · `cad_service/documents.py` ·
`src/Assembly/AssemblyGraph.cpp`), so the store wiring is **not** in the tested
commit. Without it the app never writes the new optional `families` section — the
codec, the persistence layer and the CAD/assembly records are complete and tested,
but the autosave call site does not pass a family document yet.

`ProjectContext-families.patch` is the exact hunk:

1. `import type { FamilyDocument } from '../offline/familyOccurrence';`
2. hydrate `familyDocument` from `restored?.families ?? null` next to `partContract`
3. pass `families: familyDocument` into `persistProject({…})`
4. add `familyDocument` to the autosave effect dependencies

## Test performed on a disposable worktree

```sh
git worktree add --detach /tmp/wt13 78d1063ef
ln -s "$PWD/new ui/node_modules" "/tmp/wt13/new ui/node_modules"
cd /tmp/wt13 && git apply /path/ProjectContext-families.patch
cd "/tmp/wt13/new ui" && npx tsc --noEmit -p tsconfig.json   # exit 0, no diagnostics
```

Not measured: a browser/Playwright save-reopen of a project that actually carries a
family section (no browser in this environment). The patch does not change any
existing call: `families` is optional and `null` keeps today's behaviour byte-for-byte.

## Digest and rollback

| Item | Value |
|---|---|
| Patch | `ProjectContext-families.patch` |
| SHA-256 | `a1507f227ebf11b14f18f208977e2a8e71985064446090b6b8fac1950419fca2` |
| Rollback | `git checkout -- "new ui/src/store/ProjectContext.tsx"` (the hunk only adds an optional argument) |
| Applied on | `78d1063ef` (tested commit of this return) |
