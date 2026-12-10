import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names on the "Commands:" line of a refusal's stderr. */
function commandNames(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return line!.slice('Commands: '.length).split(', ');
}

describe('runCli', () => {
  test('an unknown command exits 2 and says so', () => {
    const result = runCli(['frobnicate']);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('There is no command "frobnicate".');
  });

  test('no command at all exits 2 and says so', () => {
    const result = runCli([]);

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('No command given.');
  });

  test('the Commands: line lists the commands in alphabetical order', () => {
    const result = runCli(['frobnicate']);
    const names = commandNames(result.stderr);

    expect(names).toEqual([...names].sort());
    expect(names).toEqual([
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
