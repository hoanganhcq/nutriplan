import { proxyRequest } from '../server/api-proxy.js';

// Public MVP: edge rate limits mitigate abuse; Backend bearer auth owns tenant access.
export default { fetch: (request) => proxyRequest(request) };
