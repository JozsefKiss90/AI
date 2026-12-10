// The command line's error path: what runCli reports when no recognised
// command is given, and in what order it lists the commands it does know.
import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The comma-separated list of commands on the "Commands:" line of a stderr. */
function commandList(stderr: string): string[] {
  const line = stderr.split('\n').find((entry) => entry.startsWith('Commands: '));
  if (line === undefined) throw new Error('no Commands line in stderr');
  return line.slice('Commands: '.length).split(', ');
}

describe('runCli with an unknown command', () => {
  test('exits with 2 and names the command that was not found', () => {
    const result = runCli(['no-such-command']);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('There is no command "no-such-command".');
  });

  test('lists the known commands in alphabetical order', () => {
    const result = runCli(['no-such-command']);

    const commands = commandList(result.stderr);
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
