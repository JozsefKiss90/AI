// help: the command line's own usage. `help` lists every command's usage line,
// sorted by command name; `help <command>` writes one; a name that is no command
// is answered as any unknown command; and `--help` among a command's own
// arguments shows that command's usage line without running it.
import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { HELP_USAGE } from '@/engine/commands/help';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { LINT_USAGE } from '@/engine/commands/lint';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';

const NO_ENV: Record<string, string> = {};

/** Every command's usage line, one to a line, sorted by command name, as `help` with no argument writes it. */
const ALL_USAGE = [
  EXPORT_SCHEMAS_USAGE,
  EXPORT_STATE_USAGE,
  GENERATE_USAGE,
  HELP_USAGE,
  LINT_USAGE,
  NORMALISE_USAGE,
  PRESENCE_USAGE,
  PROMOTE_USAGE,
  PRUNE_USAGE,
  RETIRE_USAGE,
  SYNC_MATRIX_USAGE,
]
  .map((line) => `${line}\n`)
  .join('');

describe('help', () => {
  test('with no argument lists every command, including help, sorted by name, one usage line to a line', () => {
    const result = runCli(['help'], NO_ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(ALL_USAGE);
    // One line per command, and help is among them.
    expect(result.stdout.split('\n').filter((line) => line !== '')).toHaveLength(11);
    expect(result.stdout).toContain(`${HELP_USAGE}\n`);
  });

  test('with a command writes only that command\'s usage line and a newline', () => {
    for (const [argv, usage] of [
      [['help', 'generate'], GENERATE_USAGE],
      [['help', 'sync-matrix'], SYNC_MATRIX_USAGE],
      [['help', 'prune'], PRUNE_USAGE],
      [['help', 'retire'], RETIRE_USAGE],
      [['help', 'help'], HELP_USAGE],
    ] as const) {
      const result = runCli([...argv], NO_ENV);

      expect(result.exitCode).toBe(0);
      expect(result.stderr).toBe('');
      expect(result.stdout).toBe(`${usage}\n`);
    }
  });

  test('with a name that is no command exits 2, writes nothing to stdout, and the unknown-command error', () => {
    const result = runCli(['help', 'nope'], NO_ENV);
    const unknown = runCli(['nope'], NO_ENV);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(unknown.stderr);
    expect(result.stderr).toBe('There is no command "nope".\nCommands: generate, lint, sync-matrix, promote, retire, presence, normalise, prune, export-state, export-schemas, help\n');
  });

  test('the unknown command itself lists the commands, including help', () => {
    const result = runCli(['nope'], NO_ENV);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('There is no command "nope".');
    expect(result.stderr).toContain('Commands: generate, lint, sync-matrix, promote, retire, presence, normalise, prune, export-state, export-schemas, help');
  });
});

describe('`--help` among a command\'s own arguments', () => {
  test('shows that command\'s usage line and does not run it', () => {
    for (const [argv, usage] of [
      [['prune', '--help'], PRUNE_USAGE],
      [['retire', 'alpha', '--help'], RETIRE_USAGE],
      [['generate', '--help'], GENERATE_USAGE],
      [['help', '--help'], HELP_USAGE],
    ] as const) {
      const result = runCli([...argv], NO_ENV);

      expect(result.exitCode).toBe(0);
      expect(result.stderr).toBe('');
      expect(result.stdout).toBe(`${usage}\n`);
    }
  });

  test('a `--help` after the invoke separator `--` is the invoke call, not a request for the command\'s help', () => {
    // promote runs here (and refuses, since there is no vault), rather than showing its usage line.
    const result = runCli(['promote', 'alpha', '--evidence', 'path:/usr/lib/alpha', '--attest', '--', 'alpha', '--help'], NO_ENV);

    expect(result).not.toEqual({ exitCode: 0, stdout: `${PROMOTE_USAGE}\n`, stderr: '' });
  });
});
