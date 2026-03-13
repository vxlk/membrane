/**
 * Unified membrane client — picks HTTP binary or shared memory transport.
 *
 * Usage:
 *   const client = membrane('http://localhost:5000')
 *   const { data, shape } = await client.get('/api/points')
 */

import { decode, MembraneArray, MIME_TYPE } from "./decode";

export interface ShmDescriptor {
  shm: true;
  name: string;
  offset: number;
  size: number;
  dtype: number;
  shape: number[];
}

export interface MembraneClient {
  get(path: string): Promise<MembraneArray>;
}

export interface MembraneOptions {
  /** Force a specific transport. Default: auto-detect. */
  transport?: "http" | "shm";
  /** Custom fetch implementation (for Node.js or testing). */
  fetch?: typeof globalThis.fetch;
  /** Handler for shared memory descriptors. Required for shm transport. */
  shmHandler?: (descriptor: ShmDescriptor) => MembraneArray;
}

/**
 * Create a membrane client for the given base URL.
 */
export function membrane(
  baseUrl: string,
  options: MembraneOptions = {}
): MembraneClient {
  const fetchFn = options.fetch || globalThis.fetch;
  const base = baseUrl.replace(/\/+$/, "");

  return {
    async get(path: string): Promise<MembraneArray> {
      const url = `${base}${path}`;

      const resp = await fetchFn(url, {
        headers: {
          Accept: MIME_TYPE,
        },
      });

      if (!resp.ok) {
        throw new Error(`membrane: HTTP ${resp.status} for ${path}`);
      }

      const contentType = resp.headers.get("content-type") || "";

      // Check if server returned an shm descriptor (JSON)
      if (contentType.includes("application/json")) {
        const descriptor = (await resp.json()) as ShmDescriptor;
        if (descriptor.shm) {
          if (!options.shmHandler) {
            throw new Error(
              "membrane: received shm descriptor but no shmHandler configured. " +
              "Provide a shmHandler in MembraneOptions to use shared memory transport."
            );
          }
          return options.shmHandler(descriptor);
        }
        throw new Error("membrane: unexpected JSON response");
      }

      // HTTP binary transport
      if (!contentType.includes(MIME_TYPE)) {
        throw new Error(
          `membrane: unexpected content-type '${contentType}', expected '${MIME_TYPE}'`
        );
      }

      const buffer = await resp.arrayBuffer();
      return decode(buffer);
    },
  };
}
