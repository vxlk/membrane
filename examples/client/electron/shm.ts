/**
 * Shared memory bridge for Electron/Node.js environments.
 *
 * In Electron, SharedArrayBuffer is available when COOP/COEP headers are set.
 * This module handles opening named shared memory via the native addon and
 * creating TypedArray views over it.
 */

import { TypedArray, MembraneArray } from "./decode";

const DTYPE_MAP: Record<
  number,
  {
    size: number;
    ArrayType: {
      new (buffer: SharedArrayBuffer, byteOffset: number, length: number): TypedArray;
    };
  }
> = {
  1: { size: 1, ArrayType: Uint8Array },
  2: { size: 2, ArrayType: Uint16Array },
  3: { size: 4, ArrayType: Uint32Array },
  4: { size: 1, ArrayType: Int8Array },
  5: { size: 2, ArrayType: Int16Array },
  6: { size: 4, ArrayType: Int32Array },
  7: { size: 4, ArrayType: Float32Array },
  8: { size: 8, ArrayType: Float64Array },
};

export interface ShmDescriptor {
  shm: true;
  name: string;
  offset: number;
  size: number;
  dtype: number;
  shape: number[];
}

export interface ShmAddon {
  openSharedMemory(name: string, size: number): SharedArrayBuffer;
}

let addon: ShmAddon | null = null;

/**
 * Load the native shm addon. Call once at startup.
 */
export function loadAddon(addonPath?: string): void {
  const path = addonPath || "../native/build/Release/shm_addon";
  addon = require(path) as ShmAddon;
}

/**
 * Open a shared memory region from a descriptor and return a typed array view.
 */
export function openShm(descriptor: ShmDescriptor): MembraneArray {
  if (!addon) {
    throw new Error(
      "Native shm addon not loaded. Call loadAddon() first."
    );
  }

  const info = DTYPE_MAP[descriptor.dtype];
  if (!info) {
    throw new Error(`Unknown dtype code: ${descriptor.dtype}`);
  }

  const sab = addon.openSharedMemory(descriptor.name, descriptor.size);
  const nElements = descriptor.shape.reduce((a, b) => a * b, 1);
  const data = new info.ArrayType(sab, descriptor.offset, nElements);

  return {
    data,
    shape: descriptor.shape,
    dtype: descriptor.dtype,
  };
}
