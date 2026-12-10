import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names the engine registers, in the alphabetical order the "Commands:" line must list them. */
const COMMAND_NAMES = [
  'export-schemas',
  'export-state',
  'generate',
  'lint',
  'normalise',
  'presence',
  'promote',
  'prune',
  'retire',
  'sync-matrix',
];

/** The command names on the "Commands:" line of stderr, in the order they are listed. */
function commandNames(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return line!.slice('Commands: '.length).split(', ');
}

describe('runCli', () => {
  test('an unknown command exits with 2 and names the command it does not know', () => {
    const result = runCli(['definitely-not-a-command'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "definitely-not-a-command".');
  });

  test('no command at all exits with 2', () => {
    const result = runCli([], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('No command given.');
  });

  test('the commands on the "Commands:" line are every registered command, alphabetical', () => {
    const result = runCli(['definitely-not-a-command'], {});

    const names = commandNames(result.stderr);
    expect(names).toEqual([...names].sort());
    expect(names).toEqual(COMMAND_NAMES);
  });
});
