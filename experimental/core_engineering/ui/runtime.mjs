// Use the application's pinned TypeScript loader and aliases, without listening
// on a port, running Vite plugins from the workspace or loading user .env files.
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

export const root = fileURLToPath(new URL('../../../new ui/', import.meta.url));
export const uiRequire = createRequire(resolve(root, 'package.json'));

export async function withUI(run) {
  const { createServer } = await import(pathToFileURL(uiRequire.resolve('vite')));
  const server = await createServer({
    root, configFile: false, envFile: false,
    resolve: { alias: { '@kb': resolve(root, '../data/knowledge') } },
    server: { middlewareMode: true, ws: false, watch: null },
    optimizeDeps: { noDiscovery: true },
  });
  try {
    return await run(path => server.ssrLoadModule(path));
  } finally {
    await server.close();
  }
}
