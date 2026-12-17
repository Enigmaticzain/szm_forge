/**
 * Build identity for the desktop UI bundle.
 *
 * The identity is computed once per build from Git (or from SZM_BUILD_* env
 * overrides when building from an export without Git), injected into the
 * bundle as `__SZM_BUILD__`, and written next to the bundle as
 * `build-info.json` together with the SHA-256 of the emitted index.html. The
 * native application reads that manifest and the UI displays the identity, so
 * a stale or locally modified bundle is visible instead of hiding behind a
 * hard-coded version string.
 */
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import type { Plugin } from 'vite';

export interface SzmBuildIdentity {
  /** Full Git commit SHA of the source, or "unknown". */
  gitSha: string;
  /** True when tracked UI or knowledge sources differ from that commit. */
  dirty: boolean;
  /** ISO-8601 UTC build time (SOURCE_DATE_EPOCH respected). */
  buildTime: string;
  /** Git tree ID of the committed `desktop-ui` directory, or "unknown". */
  sourceTree: string;
}

function git(repoRoot: string, args: string[]): string | null {
  try {
    return execFileSync('git', args, { cwd: repoRoot, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return null;
  }
}

export function computeBuildIdentity(uiDir: string, env: NodeJS.ProcessEnv = process.env): SzmBuildIdentity {
  const repoRoot = path.resolve(uiDir, '..');
  const epoch = env.SOURCE_DATE_EPOCH ? Number(env.SOURCE_DATE_EPOCH) : NaN;
  const buildTime = env.SZM_BUILD_TIME
    ?? (Number.isFinite(epoch) ? new Date(epoch * 1000) : new Date()).toISOString();
  const gitSha = env.SZM_BUILD_SHA ?? git(repoRoot, ['rev-parse', 'HEAD']) ?? 'unknown';
  let dirty: boolean;
  if (env.SZM_BUILD_DIRTY !== undefined) {
    dirty = env.SZM_BUILD_DIRTY === '1' || env.SZM_BUILD_DIRTY === 'true';
  } else {
    // Only sources that change the bundle count; generated dist output does not.
    const status = git(repoRoot, [
      'status', '--porcelain', '--untracked-files=no', '--',
      'desktop-ui', ':(exclude)desktop-ui/dist', 'data/knowledge',
    ]);
    dirty = status === null ? true : status.length > 0;
  }
  const sourceTree = env.SZM_BUILD_SOURCE_TREE ?? git(repoRoot, ['rev-parse', 'HEAD:desktop-ui']) ?? 'unknown';
  return { gitSha, dirty, buildTime, sourceTree };
}

/** Vite plugin: define `__SZM_BUILD__` and write `build-info.json` after the bundle. */
export function szmBuildIdentity(uiDir: string): Plugin {
  const identity = computeBuildIdentity(uiDir);
  let outDir = path.join(uiDir, 'dist');
  return {
    name: 'szm-build-identity',
    config() {
      return { define: { __SZM_BUILD__: JSON.stringify(identity) } };
    },
    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir);
    },
    closeBundle() {
      const indexPath = path.join(outDir, 'index.html');
      if (!existsSync(indexPath)) return; // dev server / test runs emit no bundle
      const indexSha256 = createHash('sha256').update(readFileSync(indexPath)).digest('hex');
      const manifest = {
        schema: 'szm-forge-ui-build/1',
        app: 'desktop-ui',
        git_sha: identity.gitSha,
        dirty: identity.dirty,
        build_time: identity.buildTime,
        source_tree: identity.sourceTree,
        index_html_sha256: indexSha256,
      };
      writeFileSync(path.join(outDir, 'build-info.json'), `${JSON.stringify(manifest, null, 2)}\n`);
    },
  };
}
