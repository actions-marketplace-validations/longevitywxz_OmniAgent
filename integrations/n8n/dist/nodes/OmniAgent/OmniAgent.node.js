"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.OmniAgent = void 0;
const n8n_workflow_1 = require("n8n-workflow");
class OmniAgent {
    description = { displayName: 'OmniAgent Evidence', name: 'omniAgent', group: ['transform'], version: 1, description: 'Verify final records against a server-owned immutable evidence policy', defaults: { name: 'OmniAgent Evidence' }, inputs: ['main'], outputs: ['main'], properties: [
            { displayName: 'Evidence API URL', name: 'baseUrl', type: 'string', default: 'http://127.0.0.1:8787', required: true, description: 'Reachable host-owned REST service. Container localhost is not the host machine.' },
            { displayName: 'Report Records', name: 'records', type: 'json', default: '={{ $json.records }}', required: true, description: 'Complete JSON array with explicit references. The node cannot change source or expected scope.' }
        ] };
    async execute() {
        const input = this.getInputData(), output = [];
        for (let i = 0; i < input.length; i++) {
            try {
                const base = String(this.getNodeParameter('baseUrl', i)).replace(/\/$/, ''), url = new URL(base);
                if (!['http:', 'https:'].includes(url.protocol))
                    throw Error('Use HTTP(S) for the host evidence API.');
                let records = this.getNodeParameter('records', i);
                if (typeof records === 'string')
                    records = JSON.parse(records);
                if (!Array.isArray(records))
                    throw Error('Report records must be an array.');
                const response = await this.helpers.httpRequest({ method: 'POST', url: base + '/v1/verify/report', body: { records }, json: true, timeout: 30000 });
                const result = response.result;
                if (result?.allowed !== true || !Array.isArray(result.output))
                    throw new n8n_workflow_1.NodeOperationError(this.getNode(), 'Evidence review required: ' + String(result?.code || 'INVALID_RESPONSE'), { itemIndex: i });
                output.push({ json: { allowed: true, output: result.output, verification: result }, pairedItem: { item: i } });
            }
            catch (error) {
                if (this.continueOnFail())
                    output.push({ json: { allowed: false, output: null, error: error.message }, pairedItem: { item: i } });
                else
                    throw error;
            }
        }
        return [output];
    }
}
exports.OmniAgent = OmniAgent;
