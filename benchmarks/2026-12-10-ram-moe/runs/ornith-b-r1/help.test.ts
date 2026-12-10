import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { HELP_USAGE } from '@/engine/commands/help';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { LINT_USAGE } from '@/engine/commands/lint';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';

const ENV: Record<string, string> = {};

/** Every command's usage line, by name, reconstructed from the constants themselves. */
const USAGES: Record<string, string> = {
  generate: GENERATE_USAGE,
  lint: LINT_USAGE,
  'sync-matrix': SYNC_MATRIX_USAGE,
  promote: PROMOTE_USAGE,
  retire: RETIRE_USAGE,
  presence: PRESENCE_USAGE,
  normalise: NORMALISE_USAGE,
  prune: PRUNE_USAGE,
  'export-state': EXPORT_STATE_USAGE,
  'export-schemas': EXPORT_SCHEMAS_USAGE,
  help: HELP_USAGE,
};

describe('help, listing every command', () => {
  test('one usage line per command, sorted by name, help itself included, each on its own line', () => {
    const result = runCli(['help'], ENV);
    const expected = Object.keys(USAGES)
      .sort()
      .map((name) => USAGES[name] as string)
      .join('\n');

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${expected}\n`);
  });

  test('the lines are in alphabetical order by command name', () => {
    const result = runCli(['help'], ENV);
    const lines = result.stdout.split('\n');

    // The last split is the empty string after the trailing newline.
    expect(lines.at(-1)).toBe('');
    const body = lines.slice(0, -1);
    const names = body.map((line) => line.replace(/^Usage: /, '').split(' ')[0]);
    expect(names).toEqual([...names].sort());
    expect(names).toContain('help');
    expect(names[0]).toBe('export-schemas');
  });

  test('every line ends with a newline, including the last', () => {
    const result = runCli(['help'], ENV);
    expect(result.stdout.endsWith('\n')).toBe(true);
    expect(result.stdout.match(/\n/g)?.length).toBe(Object.keys(USAGES).length);
  });
});

describe('help <command>', () => {
  test.each([
    ['generate', GENERATE_USAGE],
    ['sync-matrix', SYNC_MATRIX_USAGE],
    ['prune', PRUNE_USAGE],
    ['retire', RETIRE_USAGE],
    ['help', HELP_USAGE],
  ])('help %s prints only that command\'s usage line and a newline', (command, usage) => {
    const result = runCli(['help', command], ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${usage}\n`);
  });
});

describe('help <name> for a name that is not a command', () => {
  test.each(['foo', 'prune!', 'genreate', 'HELP'])('help %s', (name) => {
    const result = runCli(['help', name], ENV);
    const unknown = runCli([name], ENV);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(unknown.stderr);
  });

  test('the stderr is the unknown-command message, with the command list', () => {
    const result = runCli(['help', 'foo'], ENV);

    expect(result.stderr).toBe(`There is no command "foo".\nCommands: ${Object.keys(USAGES).join(', ')}\n`);
  });
});

describe('--help among a command\'s args', () => {
  test.each([
    ['prune', ['prune', '--help'], PRUNE_USAGE],
    ['retire', ['retire', 'alpha', '--help'], RETIRE_USAGE],
    ['generate', ['generate', '--check', '--help'], GENERATE_USAGE],
    ['help', ['help', '--help'], HELP_USAGE],
  ])('%s --help prints only its usage line and does not run the command', (command, argv, usage) => {
    const result = runCli(argv, ENV);

    expect(result.exitCode).toBe(0);
    expect(result.stderr).toBe('');
    expect(result.stdout).toBe(`${usage}\n`);
  });

  test('a --help after a -- separator reaches the command, not help', () => {
    // A command's own flags end at --, so the --help after it is the command's
    // to see: prune, which does not know --, refuses with its own exit 2.
    const result = runCli(['prune', '--', '--help'], ENV);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('it does not know "--"');
  });
});
