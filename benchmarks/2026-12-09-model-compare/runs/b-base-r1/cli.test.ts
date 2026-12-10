import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

function commandNames(result: { stderr: string }): string[] {
  const line = result.stderr.split('\n').find((l) => l.startsWith('Commands: '));
  expect(line).toBeDefined();
  return (line as string).slice('Commands: '.length).split(', ');
}

describe('runCli', () => {
  test('returns exit code 2 for an unknown command', () => {
    const result = runCli(['definitely-not-a-command'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "definitely-not-a-command".');
  });

  test('lists the command names on the Commands line in alphabetical order', () => {
    const result = runCli(['definitely-not-a-command'], {});

    const names = commandNames(result);
    expect(names.length).toBeGreaterThan(0);
    expect(names).toEqual([...names].sort());
  });
});
