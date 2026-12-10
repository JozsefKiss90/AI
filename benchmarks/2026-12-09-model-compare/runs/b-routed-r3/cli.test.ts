import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

const COMMANDS = [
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

/** The commands line as runCli prints it: "Commands: " followed by the names, comma-separated. */
function commandsLine(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return line!.slice('Commands: '.length).split(', ');
}

describe('runCli', () => {
  test('an unknown command exits 2 and says what it does not know', () => {
    const result = runCli(['frobnicate'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(
      `There is no command "frobnicate".\nCommands: ${COMMANDS.join(', ')}\n`,
    );
  });

  test('no command given exits 2 and still lists the commands', () => {
    const result = runCli([], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr.startsWith('No command given.')).toBe(true);
    expect(commandsLine(result.stderr)).toEqual(COMMANDS);
  });

  test('the command names on the Commands line are sorted alphabetically', () => {
    const names = commandsLine(runCli(['frobnicate'], {}).stderr);

    expect(names).toEqual([...names].sort());
    expect(new Set(names)).toEqual(new Set(COMMANDS));
  });
});
