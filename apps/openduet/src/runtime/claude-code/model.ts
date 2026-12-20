/**
 * The model Claude Code answers with, picked in Settings. It is kept in a
 * small file beside the chats' folders, so it travels with the OpenDuet
 * folder, and read again before each reply, so a change applies to the next
 * one. Unset, OPENDUET_CLAUDE_MODEL, then Claude Code's own default.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

export const CLAUDE_MODELS = [
  { value: '', label: "Claude Code's default" },
  { value: 'opus', label: 'Opus: the most capable' },
  { value: 'sonnet', label: 'Sonnet: fast, for everyday work' },
  { value: 'haiku', label: 'Haiku: the quickest' },
] as const;

/** An alias Claude Code knows, or a full model id. */
export const validClaudeModel = (value: string) =>
  value === '' ||
  /^(opus|sonnet|haiku|opusplan)(\[1m\])?$/.test(value) ||
  /^claude-[a-z0-9.-]{3,60}(\[1m\])?$/.test(value);

export class ClaudeModelSetting {
  constructor(
    private readonly folder: string,
    private readonly fallback?: string,
  ) {}

  private get file() {
    return path.join(this.folder, 'claude-code.json');
  }

  /** What the person picked, '' for Claude Code's default, or null when they never picked. */
  picked(): string | null {
    try {
      const value = (JSON.parse(readFileSync(this.file, 'utf8')) as { model?: unknown }).model;
      return typeof value === 'string' && validClaudeModel(value) ? value : null;
    } catch {
      return null;
    }
  }

  /** The model to start Claude Code with; undefined lets Claude Code choose. */
  current(): string | undefined {
    const picked = this.picked();
    return (picked ?? this.fallback ?? '') || undefined;
  }

  set(model: string): void {
    if (!validClaudeModel(model)) throw new Error('Not a Claude model name.');
    mkdirSync(this.folder, { recursive: true });
    writeFileSync(this.file, JSON.stringify({ model }));
  }
}
