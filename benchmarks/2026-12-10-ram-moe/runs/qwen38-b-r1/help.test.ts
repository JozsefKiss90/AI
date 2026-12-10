import { afterEach, describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { HELP_USAGE } from '@/engine/commands/help';
import { LINT_USAGE } from '@/engine/commands/lint';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';
import { makeGitVault } from './fixture-git-vault';
import { removeTempDirs } from './fixture-roadmap';
import { readNote, row } from './fixture-vault';

afterEach(removeTempDirs);

/** Every command's name and usage line, in the order `help` prints them. */
const LINES: [string, string][] = [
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

/** Hermetic paths, so a command that were run by accident could not touch anything. */
const DRY = {
  AGENTIC_OS_VAULT_DIR: '/definitely/not/here',
  AGENTIC_OS_MATRIX_SNAPSHOT_DIR: '/definitely/not/there',
};

describe('help with no argument', () => {
  test('prints one line per command, sorted by command name, and ends with a newline', () => {
    const result = runCli(['help'], {});
    const names = LINES.map(([name]) => name);

    expect(names).toEqual([...names].sort());
    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${LINES.map(([, line]) => line).join('\n')}\n`);
  });

  test('includes help itself, with its own usage line', () => {
    const result = runCli(['help'], {});

    expect(result.stdout.split('\n')).toContain('Usage: help [<command>]');
  });
});

describe('help with one command', () => {
  test('prints only the usage line of the command asked for, followed by a newline', () => {
    for (const [name, line] of LINES) {
      const result = runCli(['help', name], {});

      expect(result.exitCode, name).toBe(0);
      expect(result.stderr, name).toBe('');
      expect(result.stdout, name).toBe(`${line}\n`);
    }
  });

  test('help help prints its own usage line', () => {
    const result = runCli(['help', 'help'], {});

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe('Usage: help [<command>]\n');
  });
});

describe('help with a name that is not a command', () => {
  test('exits 2, writes nothing to stdout, and says what the command line says for that name', () => {
    const asCommand = runCli(['sink-matrix'], {});
    const asked = runCli(['help', 'sink-matrix'], {});

    expect(asked.exitCode).toBe(2);
    expect(asked.stdout).toBe('');
    expect(asked.stderr).toBe(asCommand.stderr);
    expect(asCommand.stderr).toContain('There is no command "sink-matrix".');
  });

  test('the answer lists the commands, help itself among them', () => {
    const result = runCli(['help', 'sink-matrix'], {});

    expect(result.stderr).toContain('Commands:');
    expect(result.stderr).toContain(', help');
  });

  test('a flag-like name is not a command either', () => {
    const asCommand = runCli(['--check'], {});
    const asked = runCli(['help', '--check'], {});

    expect(asked.exitCode).toBe(2);
    expect(asked.stdout).toBe('');
    expect(asked.stderr).toBe(asCommand.stderr);
  });
});

describe('--help among a command\'s arguments', () => {
  test('prints the usage line of the command, and does not run the command', () => {
    const result = runCli(['prune', '--help'], DRY);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${PRUNE_USAGE}\n`);
  });

  test('whenever the flag sits among the arguments', () => {
    // Each of these calls is wrong as far as its command is concerned, so a
    // run of the command would exit 2 with a complaint; the exit 0 and the
    // bare usage line say the flag was answered before any run.
    const cases: [string[], string][] = [
      [['prune', '--help'], PRUNE_USAGE],
      [['retire', 'alpha', '--help'], RETIRE_USAGE],
      [['retire', '--help', 'alpha'], RETIRE_USAGE],
      [['generate', '--check', '--help'], GENERATE_USAGE],
      [['export-state', '--help'], EXPORT_STATE_USAGE],
      [['sync-matrix', '--help'], SYNC_MATRIX_USAGE],
    ];

    for (const [args, line] of cases) {
      const result = runCli(args, DRY);

      expect(result.exitCode, args.join(' ')).toBe(0);
      expect(result.stderr, args.join(' ')).toBe('');
      expect(result.stdout, args.join(' ')).toBe(`${line}\n`);
    }
  });

  test('a --help beyond a -- is the call being recorded, not a request for help', () => {
    const fixture = makeGitVault({ rows: [row()] });

    const result = runCli(
      ['promote', 'alpha', '--evidence', 'url:https://alpha.invalid', '--attest', '--', 'alpha', '--help'],
      fixture.env,
    );

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toContain('Promoted alpha from catalogued to implemented');
    expect(readNote(fixture.vaultDir, 'tools/alpha.md')).toContain('--help');
  });
});

describe('help called wrongly', () => {
  test('more than one name exits 2 and says what help needs', () => {
    const result = runCli(['help', 'prune', 'lint'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(`help: it does not know "lint".\n${HELP_USAGE}\n`);
  });
});
