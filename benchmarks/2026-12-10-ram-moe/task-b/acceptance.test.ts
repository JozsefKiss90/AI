// Hidden acceptance test for the ticket 08 C multi-file task. Not shown to the
// model; copied into the clone after the run. Expected values are literals
// taken from the *_USAGE constants at 533a25c.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

const USAGE: Record<string, string> = {
  'export-schemas': 'Usage: export-schemas',
  'export-state': 'Usage: export-state --out <path>',
  generate: 'Usage: generate [--check]',
  help: 'Usage: help [<command>]',
  lint: 'Usage: lint [--base <ref>] [--roadmap <roadmap checkout>]',
  normalise: 'Usage: normalise [<id>]',
  presence: 'Usage: presence <id> standing|triggered|--clear [--probe <process:…|port:…|http:…|file:…> | --active-declared yes|no]',
  promote: 'Usage: promote <id> --evidence <path:…|config:…|url:…> --attest [--probe <process:…|port:…|http:…|file:…> | --active-declared yes|no] -- <invoke call…>',
  prune: 'Usage: prune [<id>…]',
  retire: 'Usage: retire <id> --reason <why it is retired> [--replaced-by <id of the tool that replaces it>]',
  'sync-matrix': 'Usage: sync-matrix --from <roadmap checkout>',
};
const NAMES = Object.keys(USAGE).sort();

/** An environment whose every path points into an empty temp dir, so a command that runs leaves a trace. */
function sandbox(): { env: Record<string, string>; dir: string } {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'help-accept-'));
  const env: Record<string, string> = {};
  for (const key of ['AGENTIC_OS_VAULT_DIR', 'AGENTIC_OS_MATRIX_SNAPSHOT_DIR', 'AGENTIC_OS_JSON_SCHEMA_DIR']) env[key] = path.join(dir, key);
  return { env, dir };
}

describe('help (acceptance)', () => {
  test('A1 help lists every usage line, sorted by name', () => {
    const r = runCli(['help']);
    expect(r).toEqual({ exitCode: 0, stdout: NAMES.map((n) => `${USAGE[n]}\n`).join(''), stderr: '' });
  });

  test.each(NAMES)('A2 help %s prints its usage line', (name) => {
    expect(runCli(['help', name])).toEqual({ exitCode: 0, stdout: `${USAGE[name]}\n`, stderr: '' });
  });

  test('A3 help of an unknown name matches the unknown-command refusal', () => {
    const r = runCli(['help', 'no-such']);
    const unknown = runCli(['no-such']);
    expect(unknown.exitCode).toBe(2);
    expect(r).toEqual({ exitCode: 2, stdout: '', stderr: unknown.stderr });
  });

  test('A4 the unknown-command list names help too', () => {
    expect(runCli(['no-such']).stderr).toMatch(/Commands:.*\bhelp\b/);
  });

  test.each(NAMES.filter((n) => n !== 'help'))('A5 %s --help prints usage and runs nothing', (name) => {
    const { env, dir } = sandbox();
    try {
      expect(runCli([name, '--help'], env)).toEqual({ exitCode: 0, stdout: `${USAGE[name]}\n`, stderr: '' });
      expect(fs.readdirSync(dir)).toEqual([]);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  test('A6 --help after other arguments still wins', () => {
    const { env, dir } = sandbox();
    try {
      expect(runCli(['retire', 'alpha', '--reason', 'gone', '--help'], env)).toEqual({ exitCode: 0, stdout: `${USAGE.retire}\n`, stderr: '' });
      expect(runCli(['export-schemas', '--help'], env).exitCode).toBe(0);
      expect(fs.readdirSync(dir)).toEqual([]);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  test('A7 --help after a -- separator belongs to the invoke call, not to help', () => {
    const { env, dir } = sandbox();
    try {
      const r = runCli(['promote', 'alpha', '--evidence', 'url:https://alpha.invalid', '--attest', '--', 'alpha', '--help'], env);
      expect(r.stdout).not.toBe(`${USAGE.promote}\n`);
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
});
