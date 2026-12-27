import { secrets } from '../../config/secrets.js';
import { ok } from '../../shared/http.js';

const BUILTIN_PIPELINES = [
  {
    id: 'canvas_evolution',
    name: 'Canvas Evolution (Hybrid)',
    description: 'Pure-Python persistent diagram + pan/zoom + B-roll/charts (1 GB RAM friendly)',
    supports_1gb_vm: true,
  },
  {
    id: 'faceless',
    name: 'Faceless Pipeline',
    description: 'Playwright 10-style motion cards, B-roll, Wikipedia Ken Burns & web scroll',
    supports_1gb_vm: false,
  },
  {
    id: 'hyperframe',
    name: 'HyperFrames Renderer',
    description: 'Parallel Chrome + GSAP composition renderer',
    supports_1gb_vm: false,
  },
];

export async function listPipelines(_req, res) {
  try {
    const resp = await fetch(`${secrets.pythonApiUrl}/pipelines`, {
      headers: { 'X-Internal-Key': secrets.internalApiKey },
      signal: AbortSignal.timeout(2500),
    });
    if (resp.ok) {
      const json = await resp.json();
      return ok(res, json.pipelines || json.data || BUILTIN_PIPELINES, { source: 'python-registry' });
    }
  } catch {
    // Python service offline — fall back to built-in manifest summary
  }
  return ok(res, BUILTIN_PIPELINES, { source: 'fallback' });
}
