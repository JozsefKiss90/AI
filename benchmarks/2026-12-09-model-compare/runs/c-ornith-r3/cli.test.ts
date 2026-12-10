import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

describe('runCli with an unknown or missing command', () => {
  test('an unknown command exits with 2', () => {
    const result = runCli(['does-not-exist']);

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('There is no command "does-not-exist".');
  });

  test('the Commands line lists command names in alphabetical order', () => {
    const result = runCli(['does-not-exist']);

    const commandsLine = result.stderr.split('\n').find((line) => line.startsWith('Commands: '));
    const names = commandsLine!.slice('Commands: '.length).split(', ');
    const sorted = [...names].sort();

    expect(names).toEqual(sorted);
  });
});
