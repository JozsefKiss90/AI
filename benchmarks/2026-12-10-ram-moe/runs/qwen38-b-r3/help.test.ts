// help and --help: the usage line of every command, or of the one a name
// names, exactly as its module spells it.
import { afterEach, describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { HELP_USAGE } from '@/engine/commands/help';
import { LINT_USAGE } from '@/engine/commands/lint';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';
import { removeTempDirs } from './fixture-roadmap';
import { makeRepo } from './fixture-vault';

afterEach(removeTempDirs);

/** Paths no command could read, so an exit 0 with a usage line proves the command did not run. */
const ENV: Record<string, string> = {
  AGENTIC_OS_MATRIX_SNAPSHOT_DIR: '/does/not/exist/matrix-snapshot',
  AGENTIC_OS_VAULT_DIR: '/does/not/exist/vault',
};

/** The usage line of every command the engine has, by its name, in the order help lists it. */
const USAGE_LINES: [string, string][] = [
  ['export-schemas', EXPORT_SCHEMAS_USAGE],
  ['export-state', EXPORT_STATE_USAGE],
  ['generate', GENERATE_USAGE],
  ['help', HELP_USAGE],
  ['lint', LINT_USAGE],
  ['normalise', NORMALISE_USAGE],
  ['presence', PRESENCE_USAGE],
  ['promote', PROMOTE_USAGE],
  ['prune', PRUNE_USAGE],
  ['retire', RETIRE_USAGE],
  ['sync-matrix', SYNC_MATRIX_USAGE],
];

function help(...args: string[]) {
  return runCli(['help', ...args], ENV);
}

describe('help, with no argument', () => {
  test('lists every command\'s usage line, alphabetically by command name, one to a line', () => {
    const result = help();

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(USAGE_LINES.map(([, line]) => `${line}\n`).join(''));
  });
});

describe('help <command>', () => {
  test('prints only the usage line of the command it is given', () => {
    for (const [name, line] of USAGE_LINES) {
      const result = help(name);
      expect(result.exitCode, name).toBe(0);
      expect(result.stderr, name).toBe('');
      expect(result.stdout, name).toBe(`${line}\n`);
    }
  });
});

describe('help <name>, for a name that is not a command', () => {
  test('exits 2, writes nothing, and says what the command line says for that name', () => {
    const viaHelp = help('bogus');

    expect(viaHelp).toEqual(runCli(['bogus'], ENV));
    expect(viaHelp.exitCode).toBe(2);
    expect(viaHelp.stdout).toBe('');
    expect(viaHelp.stderr).toContain('There is no command "bogus".');
    expect(viaHelp.stderr).toContain('help');
  });
});

describe('--help among a command\'s arguments', () => {
  test('prints the command\'s usage line and does not run the command', () => {
    const result = runCli(['prune', '--help'], ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${PRUNE_USAGE}\n`);
  });

  test('after the command\'s own arguments', () => {
    const result = runCli(['retire', 'alpha', '--help'], ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${RETIRE_USAGE}\n`);
  });

  test('help --help prints help\'s own usage line', () => {
    const result = runCli(['help', '--help'], ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${HELP_USAGE}\n`);
  });

  test('does not fire inside the invoke call after a -- separator', () => {
    const { env } = makeRepo();

    const result = runCli(
      ['promote', 'alpha', '--evidence', 'path:/usr/bin/alpha', '--attest', '--', 'alpha', '--help'],
      env,
    );

    // The command ran: it refused on the fixture's empty vault, so the
    // --help of the invoke call stayed a value of the command.
    expect(result.exitCode).toBe(1);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('promote refused');
    expect(result.stderr).not.toContain(PROMOTE_USAGE);
  });
});
