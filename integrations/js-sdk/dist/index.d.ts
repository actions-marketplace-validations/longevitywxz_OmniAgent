export type RecordRow = Record<string, string>;
export type Column = string | number;
export type Mapping = [Column, Column];
export interface ParsedTable {
    columns: string[];
    rows: string[][];
    lines?: number[];
}
export interface AuditOptions {
    source: string | ParsedTable;
    claims: string | ParsedTable;
    keys: Mapping[];
    value: Mapping;
    unit?: Mapping | null;
    citation?: Column | null;
    requireCompleteCoverage?: boolean;
}
export interface AuditRow {
    index: number;
    status: 'COMPLETE' | 'INCOMPLETE' | 'CONFLICT' | 'OUTPUT_MISMATCH';
    code: string;
    reason: string;
    source: number | null;
    suggestion: number | null;
    line: number;
    citations: number[];
}
export interface AuditResult {
    version: string;
    scope: 'local-csv-basic';
    allowed: boolean;
    code: string;
    rows: AuditRow[];
    evidence: Record<string, unknown>;
    source_sha: string;
    claims_sha: string;
    source_columns: string[];
    claim_columns: string[];
    coverage: {
        mode: string;
        issues: unknown[];
        unchecked_source_groups: number;
    };
    summary: {
        total: number;
        passed: number;
        rejected: number;
    };
}
export interface Verification {
    allowed: boolean;
    code: string;
    reason?: string;
    output: RecordRow[] | null;
    report_sha: string | null;
    source_sha: string;
    audit: unknown;
}
export interface JobResult<T> {
    job_id: string;
    report_id: string;
    result: T;
}
export declare function auditTables(options: AuditOptions): Promise<AuditResult>;
export declare function parseCSV(text: string, delimiter?: string): ParsedTable;
export declare class EvidenceClient {
    private timeoutMs;
    readonly baseURL: string;
    constructor(baseURL?: string, timeoutMs?: number);
    private request;
    submitReport(records: RecordRow[]): Promise<JobResult<Verification>>;
    verifyReport(records: RecordRow[]): Promise<Verification>;
    verifyClaim(request: unknown): Promise<unknown>;
    compareTables(request: unknown): Promise<unknown>;
    findEvidence(request: unknown): Promise<unknown>;
    getJob(id: string): Promise<unknown>;
    getReport(id: string): Promise<unknown>;
}
