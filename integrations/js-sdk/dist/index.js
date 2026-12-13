import local from './local.cjs';
export async function auditTables(options) { return local.auditTables(options); }
export function parseCSV(text, delimiter = ',') { return local.parseCSV(text, delimiter); }
export class EvidenceClient {
    timeoutMs;
    baseURL;
    constructor(baseURL = 'http://127.0.0.1:8787', timeoutMs = 30000) {
        this.timeoutMs = timeoutMs;
        const url = new URL(baseURL);
        if (!['http:', 'https:'].includes(url.protocol))
            throw new Error('Use an HTTP(S) evidence endpoint.');
        this.baseURL = url.href.replace(/\/$/, '');
        if (!Number.isFinite(timeoutMs) || timeoutMs <= 0)
            throw new Error('timeoutMs must be positive.');
    }
    async request(path, body) { const response = await fetch(this.baseURL + path, { method: body === undefined ? 'GET' : 'POST', headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(this.timeoutMs) }); const data = await response.json(); if (!response.ok)
        throw new Error(data.reason || data.error || 'Evidence request failed.'); return data; }
    submitReport(records) { return this.request('/v1/verify/report', { records }); }
    async verifyReport(records) { return (await this.submitReport(records)).result; }
    async verifyClaim(request) { return (await this.request('/v1/verify/claim', request)).result; }
    async compareTables(request) { return (await this.request('/v1/verify/table', request)).result; }
    async findEvidence(request) { return (await this.request('/v1/evidence/search', request)).result; }
    getJob(id) { return this.request('/v1/jobs/' + encodeURIComponent(id)); }
    getReport(id) { return this.request('/v1/reports/' + encodeURIComponent(id)); }
}
