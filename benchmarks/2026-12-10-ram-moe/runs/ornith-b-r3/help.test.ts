import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { HELP_USAGE } from '@/engine/commands/help';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { LINT_USAGE } from '@/engine/commands/lint';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';

// help and --help read nothing from the environment, so an empty one suffices.
const ENV: Record<string, string> = {};

function run(...argv: string[]) {
  return runCli(argv, ENV);
}

/** Every command and its usage line, as its own module defines it, including help. */
const USAGE_ENTRIES = [
  ['generate', GENERATE_USAGE],
  ['lint', LINT_USAGE],
  ['sync-matrix', SYNC_MATRIX_USAGE],
  ['promote', PROMOTE_USAGE],
  ['retire', RETIRE_USAGE],
  ['presence', PRESENCE_USAGE],
  ['normalise', NORMALISE_USAGE],
  ['prune', PRUNE_USAGE],
  ['export-state', EXPORT_STATE_USAGE],
  ['export-schemas', EXPORT_SCHEMAS_USAGE],
  ['help', HELP_USAGE],
] as const;

/** The command names, in the order Object.keys(...).sort() gives them, by UTF-16 code unit. */
const NAMED = [...USAGE_ENTRIES].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));

/** The expected `help` listing: every command's usage line, one per line, sorted by name. */
function expectedListing(): string {
  return NAMED.map(([, usage]) => `${usage}\n`).join('');
}

describe('help with no argument', () => {
  test('lists every command, including help itself, one usage line per line, sorted by name', () => {
    const result = run('help');

    expect(result).toEqual({ exitCode: 0, stdout: expectedListing(), stderr: '' });
  });

  test('each line is that command usage line, help is among them, and the lines are sorted', () => {
    const lines = run('help').stdout.split('\n');

    // One line per command, then the empty string left after the final newline.
    expect(lines).toHaveLength(USAGE_ENTRIES.length + 1);
    expect(lines[lines.length - 1]).toBe('');
    const listed = lines.slice(0, -1);
    expect(listed).toEqual(NAMED.map(([, usage]) => usage));
    expect(listed).toContain(HELP_USAGE);
  });

  test('every command is present exactly once, and every line is non-empty', () => {
    const listed = run('help').stdout.split('\n').slice(0, -1);
    expect(listed).toHaveLength(USAGE_ENTRIES.length);
    expect(new Set(listed).size).toBe(USAGE_ENTRIES.length);
    for (const line of listed) expect(line.length).toBeGreaterThan(0);
  });
});

describe('help <command>', () => {
  test('writes only that command usage line and a newline, and exits 0', () => {
    expect(run('help', 'prune')).toEqual({ exitCode: 0, stdout: `${PRUNE_USAGE}\n`, stderr: '' });
    expect(run('help', 'export-schemas')).toEqual({ exitCode: 0, stdout: `${EXPORT_SCHEMAS_USAGE}\n`, stderr: '' });
    expect(run('help', 'help')).toEqual({ exitCode: 0, stdout: `${HELP_USAGE}\n`, stderr: '' });
  });
});

describe('help <name> for a name that is not a command', () => {
  test('exits 2, writes nothing to stdout, and matches an unknown command exactly', () => {
    const result = run('help', 'nope');
    const unknown = run('nope');

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(unknown.stderr);
    expect(unknown.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "nope".');
  });
});

describe('--help among a command arguments', () => {
  test('exits 0, writes that command usage line, and does not run the command', () => {
    expect(run('prune', '--help')).toEqual({ exitCode: 0, stdout: `${PRUNE_USAGE}\n`, stderr: '' });
    expect(run('retire', 'alpha', '--help')).toEqual({ exitCode: 0, stdout: `${RETIRE_USAGE}\n`, stderr: '' });
  });

  test('short-circuits a command that would otherwise fail, so it clearly did not run', () => {
    // With an empty env, sync-matrix has no --from and refuses; --help beats it to exit 0.
    const result = run('sync-matrix', '--help');

    expect(result).toEqual({ exitCode: 0, stdout: `${SYNC_MATRIX_USAGE}\n`, stderr: '' });
  });

  test('applies to help itself', () => {
    expect(run('help', '--help')).toEqual({ exitCode: 0, stdout: `${HELP_USAGE}\n`, stderr: '' });
  });
});

describe('--help after a -- is the command argument, not a help request', () => {
  test('so the command still runs', () => {
    // prune meets "--" before "--help", so it runs and refuses the "--" flag rather than printing usage.
    const result = run('prune', '--', '--help');

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('prune');
  });
});
