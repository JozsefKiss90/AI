import { describe, it, expect } from 'vitest';
import { runCli } from '../engine/cli';

describe('runCli', () => {
  it('should return exit code 2 for unknown command', () => {
    const result = runCli(['unknown-command']);
    expect(result.exitCode).toBe(2);
  });

  it('should list commands in alphabetical order', () => {
    const result = runCli(['unknown-command']);
    const commandsLine = result.stderr.split('\n')[1]; // Get the "Commands:" line
    const commands = commandsLine.replace('Commands: ', '').split(', ').filter(Boolean);
    
    // Check that commands are sorted alphabetically
    const sortedCommands = [...commands].sort();
    expect(commands).toEqual(sortedCommands);
  });
});