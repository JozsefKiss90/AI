// The engine's command line. Every command is run by hand: nothing here is
// called by a hook, a watcher or a schedule.
import type { CommandResult, Env } from './core/command-result';
import { generate, GENERATE_USAGE } from './commands/generate';
import { lint, LINT_USAGE } from './commands/lint';
import { syncMatrix, SYNC_MATRIX_USAGE } from './commands/sync-matrix';
import { promote, PROMOTE_USAGE } from './commands/promote';
import { retire, RETIRE_USAGE } from './commands/retire';
import { presence, PRESENCE_USAGE } from './commands/presence';
import { normalise, NORMALISE_USAGE } from './commands/normalise';
import { prune, PRUNE_USAGE } from './commands/prune';
import { exportState, EXPORT_STATE_USAGE } from './commands/export-state';
import { exportSchemas, EXPORT_SCHEMAS_USAGE } from './commands/export-schemas';

type Command = (args: string[], env: Env) => CommandResult;

const HELP_USAGE = 'Usage: help [<command>]';

const COMMANDS: Record<string, Command> = {
  help,
  generate,
  lint,
  'sync-matrix': syncMatrix,
  promote,
  retire,
  presence,
  normalise,
  prune,
  'export-state': exportState,
  'export-schemas': exportSchemas,
};

function unknown(name: string | undefined): CommandResult {
  const problem = name === undefined ? 'No command given.' : `There is no command "${name}".`;
  return { exitCode: 2, stdout: '', stderr: `${problem}\nCommands: ${Object.keys(COMMANDS).join(', ')}\n` };
}

function help(args: string[]): CommandResult {
  if (args.length === 0) return { exitCode: 0, stdout: Object.keys(USAGES).sort().map((n) => `${USAGES[n]}\n`).join(''), stderr: '' };
  const [wanted] = args;
  const usage = wanted !== undefined && Object.hasOwn(USAGES, wanted) ? USAGES[wanted] : undefined;
  return usage === undefined ? unknown(wanted) : { exitCode: 0, stdout: `${usage}\n`, stderr: '' };
}

const USAGES: Record<string, string> = {
  help: HELP_USAGE,
  'generate': GENERATE_USAGE,
  'lint': LINT_USAGE,
  'sync-matrix': SYNC_MATRIX_USAGE,
  'promote': PROMOTE_USAGE,
  'retire': RETIRE_USAGE,
  'presence': PRESENCE_USAGE,
  'normalise': NORMALISE_USAGE,
  'prune': PRUNE_USAGE,
  'export-state': EXPORT_STATE_USAGE,
  'export-schemas': EXPORT_SCHEMAS_USAGE,
};

export function runCli(argv: string[], env: Env = process.env): CommandResult {
  const [name, ...args] = argv;
  const command = name !== undefined && Object.hasOwn(COMMANDS, name) ? COMMANDS[name] : undefined;
  if (command === undefined) return unknown(name);
  const own = args.indexOf('--') === -1 ? args : args.slice(0, args.indexOf('--'));
  if (own.includes('--help')) return { exitCode: 0, stdout: `${USAGES[name as string] ?? ''}\n`, stderr: '' };
  try {
    return command(args, env);
  } catch (error) {
    return { exitCode: 1, stdout: '', stderr: `${name} failed: ${(error as Error).message}\n` };
  }
}
