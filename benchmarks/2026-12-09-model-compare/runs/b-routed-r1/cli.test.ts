// The engine's command line, for the path that refuses a command: an unknown
// or missing command is answered with exit code 2 and the list of the commands.
import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The commands the engine has, in the alphabetical order the list must carry. */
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

/** The command names on the "Commands:" line of a refusal's stderr. */
function commandsOn(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return (line as string).slice('Commands: '.length).split(', ');
}

describe('a command the engine does not have', () => {
  test('answers an unknown command with exit code 2 and the name it was given', () => {
    const result = runCli(['nope']);

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "nope".');
  });

  test('answers a missing command with exit code 2', () => {
    const result = runCli([]);

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('No command given.');
  });

  test('lists every command on the "Commands:" line, alphabetically', () => {
    const result = runCli(['nope']);

    expect(commandsOn(result.stderr)).toEqual(COMMAND_NAMES);
  });
});
