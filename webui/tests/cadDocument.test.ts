/**
 * Unit checks for webui/src/utils/cadDocument.ts (Assignment 010).
 *
 * Run from the repository root:
 *   node --test webui/tests/cadDocument.test.ts
 * Node 22 strips the TypeScript types; no bundler or browser is involved, so
 * this exercises the same functions the CAD workbench imports.
 */
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  conflictBanner,
  describeDerived,
  parseCadError,
  saveFailureHint,
} from '../src/utils/cadDocument.ts';

const conflictPayload = {
  detail: {
    error: 'revision_conflict',
    message: 'stale document revision: expected revision 1; current revision is 2',
    document_id: 'b3d0f0c4-59f6-4a9f-9d0d-5a3c3a1b6f11',
    expected_revision: 1,
    current_revision: 2,
    current_updated_at: '2026-12-12T10:00:00+00:00',
    next_actions: {
      reload: 'GET /cad/documents/b3d0f0c4-... to reopen revision 2',
      reapply: "PUT ... with expected_revision=2 and on_conflict='reapply'",
    },
  },
};

test('a stale save is classified as a revision conflict with both resolutions', () => {
  const error = parseCadError(409, conflictPayload);
  assert.equal(error.kind, 'revision_conflict');
  assert.equal(error.expectedRevision, 1);
  assert.equal(error.currentRevision, 2);
  assert.equal(error.documentId, 'b3d0f0c4-59f6-4a9f-9d0d-5a3c3a1b6f11');
  assert.equal(error.canReload, true);
  assert.equal(error.canReapply, true);
  assert.equal(error.retryable, false);
  assert.match(error.message, /current revision is 2/);
});

test('the conflict banner names both revisions and offers reload and reapply', () => {
  const banner = conflictBanner(parseCadError(409, conflictPayload), {
    documentName: 'bolted-plate',
    myRevision: 1,
  });
  assert.ok(banner, 'a conflict must render a banner');
  assert.equal(banner.title, 'Revision conflict');
  assert.match(banner.detail, /bolted-plate/);
  assert.match(banner.detail, /editing revision 1/);
  assert.match(banner.detail, /revision 2/);
  assert.match(banner.detail, /Nothing was written/);
  assert.deepEqual(banner.actions.map(action => action.id), ['reload', 'reapply']);
  assert.match(banner.actions[0].label, /RELOAD r2/);
  assert.match(banner.actions[1].label, /REAPPLY MY EDIT .* r3/);
});

test('non-conflict failures never offer an overwrite', () => {
  const banner = conflictBanner(parseCadError(422, {
    detail: {
      error: 'geometry_build_failed',
      message: 'kernel rejected the definition: mesh fallback result is empty',
      current_revision: 1,
    },
  }));
  assert.equal(banner, null);
});

test('geometry rejection is not retryable and keeps the stored revision intact', () => {
  const error = parseCadError(422, {
    detail: {
      error: 'geometry_build_failed',
      message: 'kernel rejected the definition: mesh fallback result is empty or not watertight',
      document_id: 'doc-1',
      expected_revision: 1,
      current_revision: 1,
    },
  });
  assert.equal(error.kind, 'geometry_build_failed');
  assert.equal(error.retryable, false);
  assert.equal(error.canReapply, false);
  assert.match(saveFailureHint(error), /previously saved revision is unchanged/);
});

test('a failed durable write is retryable and exposes the stored revision', () => {
  const error = parseCadError(500, {
    detail: {
      error: 'write_failed',
      message: 'cannot write CAD document doc-1: [Errno 28] No space left on device',
      document_id: 'doc-1',
      current_revision: 1,
    },
  });
  assert.equal(error.kind, 'write_failed');
  assert.equal(error.retryable, true);
  assert.equal(error.canReload, true);
  assert.equal(error.canReapply, false);
  assert.equal(error.currentRevision, 1);
});

test('string, validation-array and transport failures stay readable', () => {
  const notFound = parseCadError(404, { detail: 'CAD document not found' });
  assert.equal(notFound.kind, 'document_not_found');
  assert.equal(notFound.message, 'CAD document not found');

  const future = parseCadError(409, { detail: 'document schema 3 is newer than supported schema 2' });
  assert.equal(future.kind, 'unsupported_schema');
  assert.match(saveFailureHint(future), /newer schema/);

  const invalid = parseCadError(422, {
    detail: [{ loc: ['body', 'name'], msg: 'document name must not be blank' }],
  });
  assert.equal(invalid.kind, 'invalid_request');
  assert.match(invalid.message, /body\.name: document name must not be blank/);

  const offline = parseCadError(0, undefined, 'CAD service unreachable');
  assert.equal(offline.kind, 'network');
  assert.equal(offline.retryable, true);
  assert.match(offline.message, /unreachable/);

  const html = parseCadError(502, '<html>bad gateway</html>');
  assert.equal(html.kind, 'server_error');
});

test('derived mesh and measurement staleness is described honestly', () => {
  const current = describeDerived({
    revision: 2,
    derived_mesh: { state: 'current', source_revision: 2 },
    derived_results: { state: 'current', source_revision: 2 },
  });
  assert.equal(current.stale, false);
  assert.equal(current.label, 'r2: mesh r2 · measurements r2');

  const afterEdit = describeDerived({
    revision: 3,
    derived_mesh: { state: 'invalidated_by_source_revision', source_revision: null },
    derived_results: { state: 'invalidated_by_source_revision', source_revision: null },
  });
  assert.equal(afterEdit.stale, true);
  assert.equal(afterEdit.label, 'r3: mesh stale · measurements stale');

  const fresh = describeDerived({
    revision: 1,
    derived_mesh: { state: 'not_generated', source_revision: null },
    derived_results: { state: 'not_measured', source_revision: null },
  });
  assert.equal(fresh.label, 'r1: mesh not generated · measurements not measured');
  assert.equal(fresh.stale, false);

  const migrated = describeDerived({
    revision: 4,
    derived_mesh: { state: 'invalidated_by_schema_migration' },
    derived_results: { state: 'invalidated_by_schema_migration' },
  });
  assert.equal(migrated.stale, true);
  assert.match(migrated.label, /stale \(schema migrated\)/);
});
