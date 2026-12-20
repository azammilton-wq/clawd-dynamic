/**
 * Files a Claude Code run made, recorded as the job's artifacts, so the chat
 * shows each under the answer as a file card it can open and download.
 */
import { eq } from 'drizzle-orm';
import type { Database } from '../../db/client.ts';
import { artifact, job } from '../../db/schema.ts';
import { newId } from '../../ids.ts';
import type { MadeFile } from './files.ts';

export function claudeFileRecorder(db: Database) {
  return async (jobId: string, files: MadeFile[]): Promise<void> => {
    const [row] = await db.select({ spaceId: job.spaceId }).from(job).where(eq(job.id, jobId));
    if (!row || !files.length) return;
    await db.insert(artifact).values(
      files.map((file) => ({
        id: newId('art'),
        spaceId: row.spaceId,
        jobId,
        sourceJobId: jobId,
        area: 'work',
        path: file.path,
        kind: 'binary',
        contentHash: file.hash,
        mime: file.mime,
        size: file.size,
      })),
    );
  };
}
