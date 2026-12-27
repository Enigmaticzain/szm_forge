// JSON on stdin/stdout. No project file writes or live browser storage.
import { readFileSync } from 'node:fs';
import { withUI } from './runtime.mjs';

try {
  const mode = process.argv[2] ?? 'block';
  const result = await withUI(async load => {
    const adapter = await load('/../experimental/core_engineering/ui/projection.ts');
    if (mode === 'gearbox') {
      const gear = await load('/../experimental/core_engineering/ui/gearbox.ts');
      return gear.demonstrate();
    }
    const value = JSON.parse(readFileSync(0, 'utf8'), (_, x) => {
      if (typeof x === 'number' && (!Number.isFinite(x) || (Number.isInteger(x) && !Number.isSafeInteger(x)))) {
        throw new Error('Expected finite numbers and safe integers; encode large IDs as strings.');
      }
      return x;
    });
    if (mode === 'contract') return adapter.reopenContract(value);
    if (mode === 'block') return adapter.roundTripBlock(value);
    throw new Error('Unsupported operation');
  });
  console.log(JSON.stringify(result));
} catch (error) {
  console.error(JSON.stringify({ error: error.message }));
  process.exitCode = 1;
}
