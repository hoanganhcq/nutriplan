import { proxyRequest } from '../server/api-proxy.js';

// Deployment Protection must cover the entire project, including this function.
export default { fetch: (request) => proxyRequest(request) };
