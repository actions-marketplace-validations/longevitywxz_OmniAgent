# n8n community node

Build with `npm install --ignore-scripts && npm run build`; `npm pack` creates an installable community package. Install that package only in your own n8n custom/community-node environment. This is a community implementation, not an official n8n endorsement or registry publication.

Configure the reachable OmniAgent REST URL and complete candidate records. The policy is fixed by the REST server operator. The node blocks rejected reports by default. If n8n's Continue On Fail is explicitly enabled, failures have `allowed:false, output:null`; downstream must not treat them as verified. Container deployments must use a reachable service address. No model/provider credentials are used by this node.
