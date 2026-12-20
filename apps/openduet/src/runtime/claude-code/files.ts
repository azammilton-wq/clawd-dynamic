/**
 * The files a Claude Code run made or changed in the chat's folder, so each
 * one is shown under the answer as a file card, the same as files OpenDuet's
 * own tools save.
 */
import { createHash } from 'node:crypto';
import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';

export type FileMark = { size: number; mtimeMs: number };
export type MadeFile = { path: string; size: number; hash: string; mime: string };

/** Folders that hold tools' own working state, not anything made for the person. */
const SKIP_DIR = /^(\..*|node_modules|__pycache__|venv|\.venv)$/;
const MAX_FILES = 2_000;
const MAX_DEPTH = 8;
/** The largest file turned into a card; larger ones stay in the folder. */
export const MAX_CARD_BYTES = 200 * 1024 * 1024;

/** What is in the folder now, by path relative to it, with `/` between parts. */
export async function markFiles(root: string): Promise<Map<string, FileMark>> {
  const marks = new Map<string, FileMark>();
  const walk = async (dir: string, depth: number) => {
    if (depth > MAX_DEPTH || marks.size >= MAX_FILES) return;
    let entries: import('node:fs').Dirent[];
    try {
      entries = await readdir(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      if (marks.size >= MAX_FILES) return;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        if (!SKIP_DIR.test(entry.name)) await walk(full, depth + 1);
      } else if (entry.isFile() && !entry.name.startsWith('.') && !entry.name.startsWith('~$')) {
        const info = await stat(full).catch(() => null);
        if (info)
          marks.set(path.relative(root, full).split(path.sep).join('/'), {
            size: info.size,
            mtimeMs: info.mtimeMs,
          });
      }
    }
  };
  await walk(root, 0);
  return marks;
}

/** The files that are new or changed since `before`, with their hashes. */
export async function madeFiles(root: string, before: Map<string, FileMark>): Promise<MadeFile[]> {
  const after = await markFiles(root);
  const made: MadeFile[] = [];
  for (const [rel, mark] of after) {
    const was = before.get(rel);
    if (was && was.size === mark.size && was.mtimeMs === mark.mtimeMs) continue;
    if (mark.size > MAX_CARD_BYTES) continue;
    const bytes = await readFile(path.join(root, ...rel.split('/'))).catch(() => null);
    if (!bytes) continue;
    made.push({
      path: rel,
      size: bytes.byteLength,
      hash: createHash('sha256').update(bytes).digest('hex'),
      mime: mimeOf(rel),
    });
  }
  return made.sort((a, b) => a.path.localeCompare(b.path));
}

const MIME: Record<string, string> = {
  txt: 'text/plain',
  md: 'text/markdown',
  csv: 'text/csv',
  json: 'application/json',
  html: 'text/html',
  htm: 'text/html',
  xml: 'application/xml',
  pdf: 'application/pdf',
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  gif: 'image/gif',
  webp: 'image/webp',
  svg: 'image/svg+xml',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  xlsm: 'application/vnd.ms-excel.sheet.macroEnabled.12',
  xls: 'application/vnd.ms-excel',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  doc: 'application/msword',
  pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
  ppt: 'application/vnd.ms-powerpoint',
  msg: 'application/vnd.ms-outlook',
  eml: 'message/rfc822',
  zip: 'application/zip',
  py: 'text/x-python',
  js: 'text/javascript',
  ts: 'text/plain',
};

export function mimeOf(file: string): string {
  const ext = file.split('.').pop()?.toLowerCase() ?? '';
  return MIME[ext] ?? 'application/octet-stream';
}
