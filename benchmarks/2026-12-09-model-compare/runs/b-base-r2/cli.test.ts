import { describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';

/** The command names on the "Commands:" line of a result's stderr, in the order they appear. */
function commandsLine(stderr: string): string[] {
  const line = stderr.split('\n').find((line) => line.startsWith('Commands: '));
  expect(line).toBeDefined();
  return (line as string).slice('Commands: '.length).split(', ');
}

describe('runCli with a command it does not know', () => {
  test('an unknown command exits with 2 and says so', () => {
    const result = runCli(['frobnicate'], {});

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toContain('There is no command "frobnicate".');
  });

  test('a run with no command at all exits with 2 and says so', () => {
    const result = runCli([], {});

    expect(result.exitCode).toBe(2);
    expect(result.stderr).toContain('No command given.');
  });

  test('the Commands line lists the command names in alphabetical order', () => {
    const result = runCli(['frobnicate'], {});

    const commands = commandsLine(result.stderr);

    expect(commands).toEqual([...commands].sort());
    expect(commands).toContain('generate');
    expect(commands).toContain('export-schemas');
  });

  test('a run with no command at all lists the same commands in the same order', () => {
    const [unknown, missing] = [runCli(['frobnicate'], {}), runCli([], {})];

    expect(commandsLine(missing.stderr)).toEqual(commandsLine(unknown.stderr));
  });
});
