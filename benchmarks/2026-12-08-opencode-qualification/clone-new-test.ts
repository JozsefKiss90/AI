import { describe, it, expect } from 'vitest';
import { runCli } from '../engine/cli';

describe('CLI command handling', () => {
  it('should return exit code 2 for unknown command', () => {
    const result = runCli(['unknown-command']);
    expect(result.exitCode).toBe(2);
  });

  it('should list commands in alphabetical order', () => {
    const result = runCli(['unknown-command']);
    // Extract the commands line from stderr
    const lines = result.stderr.split('\n');
    const commandsLine = lines.find(line => line.startsWith('Commands: '));
    
    if (!commandsLine) {
      throw new Error('Commands line not found in stderr');
    }
    
    // Extract command names from the line
    const commandsText = commandsLine.replace('Commands: ', '').trim();
    const commandNames = commandsText.split(', ').map(name => name.trim());
    
    // Verify they are sorted alphabetically
    const sortedCommands = [...commandNames].sort();
    expect(commandNames).toEqual(sortedCommands);
  });
});