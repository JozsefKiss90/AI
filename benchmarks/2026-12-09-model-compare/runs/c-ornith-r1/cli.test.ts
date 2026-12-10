import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** A bare env: the unknown/missing-command path never runs a command, so nothing here is used. */
const env = {};

describe('runCli with no valid command', () => {
  test('an unknown command exits with 2', () => {
    const result = runCli(['does-not-exist'], env);

    expect(result.exitCode).toBe(2);
  });

  test('the Commands line lists the command names in alphabetical order', () => {
    const result = runCli(['does-not-exist'], env);

    const commandsLine = result.stderr.split('\n').find((line) => line.startsWith('Commands: '));
    expect(commandsLine).toBeDefined();
    const names = commandsLine!.slice('Commands: '.length).split(', ');

    expect(names).toEqual([...names].sort());
    expect(names).toEqual(['export-schemas', 'export-state', 'generate', 'lint', 'normalise', 'presence', 'promote', 'prune', 'retire', 'sync-matrix']);
  });
});
