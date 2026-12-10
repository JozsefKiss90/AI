import { afterEach, describe, expect, test } from 'vitest';
import { runCli } from '@/engine/cli';
import { EXPORT_SCHEMAS_USAGE } from '@/engine/commands/export-schemas';
import { EXPORT_STATE_USAGE } from '@/engine/commands/export-state';
import { GENERATE_USAGE } from '@/engine/commands/generate';
import { HELP_USAGE } from '@/engine/commands/help';
import { LINT_USAGE } from '@/engine/commands/lint';
import { NORMALISE_USAGE } from '@/engine/commands/normalise';
import { PRESENCE_USAGE } from '@/engine/commands/presence';
import { PROMOTE_USAGE } from '@/engine/commands/promote';
import { PRUNE_USAGE } from '@/engine/commands/prune';
import { RETIRE_USAGE } from '@/engine/commands/retire';
import { SYNC_MATRIX_USAGE } from '@/engine/commands/sync-matrix';
import { VOCABULARY, makeGitVault } from './fixture-git-vault';
import { readTree, removeTempDirs } from './fixture-roadmap';
import { type FixtureMatrix, row, writeSnapshot } from './fixture-vault';

afterEach(removeTempDirs);

/** Every command the line can run, with its usage line, in the order the line knows it. */
const EVERY_COMMAND: [string, string][] = [
  ['generate', GENERATE_USAGE],
  ['lint', LINT_USAGE],
  ['sync-matrix', SYNC_MATRIX_USAGE],
  ['promote', PROMOTE_USAGE],
  ['retire', RETIRE_USAGE],
  ['presence', PRESENCE_USAGE],
  ['normalise', NORMALISE_USAGE],
  ['prune', PRUNE_USAGE],
  ['export-state', EXPORT_STATE_USAGE],
  ['export-schemas', EXPORT_SCHEMAS_USAGE],
  ['help', HELP_USAGE],
];

function help(...args: string[]) {
  return runCli(['help', ...args], {});
}

describe('help with no argument', () => {
  test('gives the usage line of every command, including help, one per line, alphabetically', () => {
    const expected = [
      EXPORT_SCHEMAS_USAGE,
      EXPORT_STATE_USAGE,
      GENERATE_USAGE,
      HELP_USAGE,
      LINT_USAGE,
      NORMALISE_USAGE,
      PRESENCE_USAGE,
      PROMOTE_USAGE,
      PRUNE_USAGE,
      RETIRE_USAGE,
      SYNC_MATRIX_USAGE,
    ]
      .join('\n') + '\n';

    const result = help();

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe(expected);
    expect(result.stderr).toBe('');
  });

  test('has one line per command, each a usage line, and every line ends with a newline', () => {
    const result = help();
    const lines = result.stdout.split('\n');

    expect(lines.at(-1)).toBe('');
    expect(lines.slice(0, -1)).toHaveLength(EVERY_COMMAND.length);
    for (const line of lines.slice(0, -1)) {
      expect(EVERY_COMMAND.some(([, usageLine]) => usageLine === line)).toBe(true);
    }
  });
});

describe('help <command>', () => {
  test.each(EVERY_COMMAND)('gives only the usage line of %s', (name, usageLine) => {
    const result = help(name);

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe(`${usageLine}\n`);
    expect(result.stderr).toBe('');
  });
});

describe('help <name> for a name that is not a command', () => {
  test('exits with 2, gives nothing to stdout, and the line\'s own words for that name', () => {
    const result = help('nope');

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(runCli(['nope'], {}).stderr);
  });

  test('lists every command, including help, as the line does', () => {
    const result = help('nope');

    expect(result.stderr).toBe(
      `There is no command "nope".\nCommands: ${EVERY_COMMAND.map(([name]) => name).join(', ')}\n`,
    );
  });
});

describe('help with more than one argument', () => {
  test('refuses with its usage line', () => {
    const result = help('prune', 'lint');

    expect(result.exitCode).toBe(2);
    expect(result.stdout).toBe('');
    expect(result.stderr).toBe(`help: it takes at most one <command>.\n${HELP_USAGE}\n`);
  });
});

describe('--help among the arguments of a command', () => {
  test.each(EVERY_COMMAND)('gives the usage line of %s and nothing else', (name, usageLine) => {
    const result = runCli([name, '--help'], {});

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe(`${usageLine}\n`);
    expect(result.stderr).toBe('');
  });

  test('wherever the flag stands among the arguments', () => {
    expect(runCli(['retire', 'alpha', '--help'], {})).toEqual({ exitCode: 0, stdout: `${RETIRE_USAGE}\n`, stderr: '' });
    expect(runCli(['prune', 'beta', '--help'], {})).toEqual({ exitCode: 0, stdout: `${PRUNE_USAGE}\n`, stderr: '' });
    expect(runCli(['help', 'prune', '--help'], {})).toEqual({ exitCode: 0, stdout: `${HELP_USAGE}\n`, stderr: '' });
  });

  test('a --help after the -- separator is data the command passes on, so the command runs', () => {
    // promote takes everything after -- as the invoke call it attests, one argument per word.
    const { env } = makeGitVault({ rows: [row()] });

    const result = runCli(['promote', 'alpha', '--evidence', 'url:https://alpha.invalid', '--attest', '--', 'alpha', '--help'], env);

    expect(result.exitCode).toBe(0);
    expect(result.stdout).not.toBe(`${PROMOTE_USAGE}\n`);
  });

  test('runs nothing: prune --help on a note that qualifies deletes it not', () => {
    const { vaultDir, env } = betaLeftTheMatrix();
    const before = readTree(vaultDir);

    const result = runCli(['prune', '--help'], env);

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe(`${PRUNE_USAGE}\n`);
    expect(result.stderr).toBe('');
    expect(readTree(vaultDir)).toEqual(before);
  });
});

const ALPHA = row();
const BETA = row({ ID: 'beta', Tool: 'Beta', Cluster: 'Hosts', 'Cluster ID': '0B' });

/**
 * A vault generated from alpha and beta, whose snapshot then lost beta, and
 * generated again: beta's note qualifies for prune.
 */
function betaLeftTheMatrix() {
  const fixture = makeGitVault({ rows: [ALPHA, BETA] });
  const onlyAlpha: FixtureMatrix = { rows: [ALPHA] };
  writeSnapshot(fixture.env.AGENTIC_OS_MATRIX_SNAPSHOT_DIR as string, {
    ...onlyAlpha,
    raw: { vocabulary: `${JSON.stringify(VOCABULARY)}\n`, ...onlyAlpha.raw },
  });
  const generated = runCli(['generate'], fixture.env);
  if (generated.exitCode !== 0) throw new Error(generated.stderr);
  return fixture;
}
