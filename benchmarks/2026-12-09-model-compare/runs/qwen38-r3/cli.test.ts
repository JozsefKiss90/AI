import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names on the "Commands:" line of a stderr report. */
function commandsFromStderr(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  if (line === undefined) throw new Error('No "Commands:" line in stderr');
  return line.slice('Commands: '.length).split(', ');
}

describe('the command line', () => {
  test('an unknown command is refused with exit code 2', () => {
    const result = runCli(['frobnicate'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('There is no command "frobnicate".');
  });

  test('no command at all is refused with exit code 2', () => {
    const result = runCli([], {});

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('No command given.');
  });

  test('the "Commands:" line lists the command names alphabetically', () => {
    const result = runCli(['frobnicate'], {});

    const commands = commandsFromStderr(result.stderr);
    expect(commands).toEqual([...commands].sort());
    expect(commands).toEqual([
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
    ]);
  });
});
