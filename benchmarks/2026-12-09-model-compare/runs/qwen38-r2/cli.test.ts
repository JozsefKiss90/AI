import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names listed on the "Commands:" line of a refused run's stderr. */
function listedCommands(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  if (line === undefined) throw new Error(`No "Commands:" line in ${JSON.stringify(stderr)}`);
  return line.slice('Commands: '.length).split(', ');
}

describe('runCli with a command it does not know', () => {
  test('an unknown command returns exit code 2 and says so', () => {
    const result = runCli(['definitely-not-a-command']);

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "definitely-not-a-command".');
  });

  test('no command at all returns exit code 2 and says so', () => {
    const result = runCli([]);

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('No command given.');
  });

  test('the Commands line lists the commands in alphabetical order', () => {
    const result = runCli(['definitely-not-a-command']);

    const commands = listedCommands(result.stderr);

    // The list must not be vacuous: a few commands we expect to see.
    expect(commands).toContain('generate');
    expect(commands).toContain('lint');
    expect(commands).toContain('sync-matrix');
    // And it must already be in alphabetical order.
    expect(commands).toEqual([...commands].sort());
  });
});
