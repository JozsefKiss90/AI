import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names on the "Commands:" line of a run's stderr. */
function commandNames(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  if (line === undefined) return [];
  return line.slice('Commands: '.length).split(', ');
}

describe('runCli with a command it does not have', () => {
  test('returns exit code 2 for an unknown command, or for none at all', () => {
    expect(runCli(['frobnicate'], {}).exitCode).toBe(2);
    expect(runCli(['frobnicate'], {}).stderr).toContain('There is no command "frobnicate".');
    expect(runCli([], {}).exitCode).toBe(2);
    expect(runCli([], {}).stderr).toContain('No command given.');
  });

  test('lists the commands it does have, in alphabetical order', () => {
    const result = runCli(['frobnicate'], {});

    const names = commandNames(result.stderr);

    expect(names).toContain('generate');
    expect(names).toContain('lint');
    expect(names).toContain('sync-matrix');
    expect(names).toEqual([...names].sort());
  });
});
