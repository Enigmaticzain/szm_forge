/**
 * Tests for the standard-parts catalogue guard (assignment 011 / F08).
 *
 * Run from webui/:  npm run test:catalog
 * (node --test with TypeScript type stripping — no browser or bundler needed.)
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  blockedReason,
  defaultParamsFor,
  describeLibError,
  optionStatus,
} from './standardPartsCatalog.ts';

const hexBolt = {
  part: 'hex_bolt',
  spec_kind: 'fastener',
  label: 'Hex bolt (partial/full thread)',
  source: 'ISO 4017 / DIN 933 head',
  params: [
    {
      key: 'size',
      label: 'Thread size',
      type: 'select',
      default: 'M8',
      options: [
        { value: 'M8', label: 'M8' },
        { value: '1/4-20', label: '1/4-20' },
        { value: '3/8-16', label: '3/8-16' },
      ],
    },
    { key: 'length', label: 'Under-head length', type: 'number', default: 40, min: 8, max: 400, step: 5 },
    { key: 'thread', label: 'Thread coverage', type: 'select', default: 'partial',
      options: [{ value: 'full', label: 'full' }, { value: 'partial', label: 'partial' }] },
  ],
};

test('a current value that is no longer offered stays visible but unavailable', () => {
  const rows = optionStatus(hexBolt.params[0], '1/4-19');
  assert.equal(rows.length, 4);
  const stale = rows.find(r => r.value === '1/4-19');
  assert.ok(stale);
  assert.equal(stale.supported, false);
  assert.equal(rows.filter(r => !r.supported).length, 1);
  assert.ok(rows.filter(r => r.supported).every(r => r.value !== '1/4-19'));
});

test('an offered value is never marked unavailable', () => {
  const rows = optionStatus(hexBolt.params[0], '1/4-20');
  assert.ok(rows.every(r => r.supported));
});

test('no blocked reason for a fully buildable form', () => {
  assert.equal(blockedReason(hexBolt, defaultParamsFor(hexBolt)), null);
  assert.equal(blockedReason(hexBolt, { size: '1/4-20', length: 40, thread: 'partial' }), null);
  assert.equal(blockedReason(undefined, {}), null);
});

test('an unbuildable designation blocks insertion and names alternatives', () => {
  const reason = blockedReason(hexBolt, { size: '1/4-19', length: 40, thread: 'partial' });
  assert.ok(reason);
  assert.match(reason, /1\/4-19/);
  assert.match(reason, /not buildable/);
  assert.match(reason, /M8/);
});

test('an out-of-window length blocks insertion with the limit', () => {
  assert.match(String(blockedReason(hexBolt, { size: 'M8', length: 500 })), /at most 400/);
  assert.match(String(blockedReason(hexBolt, { size: 'M8', length: 2 })), /at least 8/);
  assert.match(String(blockedReason(hexBolt, { size: 'M8', length: 'long' })), /must be a number/);
});

test('structured 422 becomes one sentence with the nearest value', () => {
  const body = {
    detail: {
      error: 'unsupported_option',
      message: "'1/4-19' is not an offered thread size for hex_bolt",
      hints: [{ parameter: 'size', suggested: ['1/4-20', '1/4-28'], message: 'x' }],
    },
  };
  const text = describeLibError(422, body);
  assert.match(text, /not an offered thread size/);
  assert.match(text, /try 1\/4-20\/1\/4-28/);
  assert.ok(!text.includes('{'), 'must not leak raw JSON to the operator');
});

test('numeric suggestions are rendered too', () => {
  const text = describeLibError(422, {
    detail: {
      message: 'Under-head length must be 8..400 mm',
      hints: [{ parameter: 'length', suggested: 400, message: 'x' }],
    },
  });
  assert.match(text, /try 400/);
});

test('legacy string detail and unknown bodies still produce a usable line', () => {
  assert.match(describeLibError(422, { detail: 'old style error' }), /old style error/);
  assert.equal(describeLibError(503, null), 'HTTP 503: request rejected by the CAD service');
  assert.equal(describeLibError(500, 'boom'), 'HTTP 500: request rejected by the CAD service');
});

test('defaults come from the catalogue, never a hard-coded size list', () => {
  const defaults = defaultParamsFor(hexBolt);
  assert.deepEqual(defaults, { size: 'M8', length: 40, thread: 'partial' });
});
