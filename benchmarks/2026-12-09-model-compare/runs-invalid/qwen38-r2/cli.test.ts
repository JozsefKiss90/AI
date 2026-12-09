// The command line itself: an unknown or missing command exits with code 2 and
// lists the commands it does have, in alphabetical order.
import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names on the "Commands:" line of a usage message. */
function commandNames(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return line!.slice('Commands: '.length).trim().split(', ');
}

describe('runCli with an unknown or missing command', () => {
  test('an unknown command exits with code 2 and names it', () => {
    const result = runCli(['frobnicate'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "frobnicate".');
  });

  test('no command at all exits with code 2', () => {
    const result = runCli([], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('No command given.');
  });

  test('the "Commands:" line lists the command names in alphabetical order', () => {
    const result = runCli(['frobnicate'], {});

    const names = commandNames(result.stderr);

    expect(names.length).toBeGreaterThan(0);
    expect(names).toEqual([...names].sort());
  });
});
