export interface ThoughtTrace {
  stage: string;
  details: Record<string, unknown>;
}

export interface SourceCitation {
  provider: string;
  connectionId: string;
  fileId: string;
  fileName: string;
  drivePath?: string | null;
  fragment: string;
  sourceUrl: string | null;
  score: number | null;
}

