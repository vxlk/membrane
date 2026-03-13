/**
 * Decode membrane wire format → TypedArray + shape.
 *
 * Wire format:
 *   [dtype: u8][ndim: u8][flags: u16 LE][shape: ndim × u32 LE][data: raw bytes LE]
 *
 * Returns a view into the original buffer (no copy).
 */

export type TypedArray =
  | Uint8Array
  | Uint16Array
  | Uint32Array
  | Int8Array
  | Int16Array
  | Int32Array
  | Float32Array
  | Float64Array;

export interface MembraneArray {
  data: TypedArray;
  shape: number[];
  dtype: number;
}

interface DtypeInfo {
  size: number;
  ArrayType: {
    new (buffer: ArrayBuffer, byteOffset: number, length: number): TypedArray;
  };
}

const DTYPE_MAP: Record<number, DtypeInfo> = {
  1: { size: 1, ArrayType: Uint8Array },
  2: { size: 2, ArrayType: Uint16Array },
  3: { size: 4, ArrayType: Uint32Array },
  4: { size: 1, ArrayType: Int8Array },
  5: { size: 2, ArrayType: Int16Array },
  6: { size: 4, ArrayType: Int32Array },
  7: { size: 4, ArrayType: Float32Array },
  8: { size: 8, ArrayType: Float64Array },
};

export const MIME_TYPE = "application/x-membrane";

export function decode(buffer: ArrayBuffer): MembraneArray {
  const view = new DataView(buffer);

  if (buffer.byteLength < 4) {
    throw new Error("Buffer too short for membrane header");
  }

  const dtype = view.getUint8(0);
  const ndim = view.getUint8(1);
  // flags at offset 2, u16 LE — reserved

  const info = DTYPE_MAP[dtype];
  if (!info) {
    throw new Error(`Unknown dtype code: ${dtype}`);
  }

  const headerSize = 4 + ndim * 4;
  if (buffer.byteLength < headerSize) {
    throw new Error("Buffer too short for shape data");
  }

  const shape: number[] = [];
  for (let i = 0; i < ndim; i++) {
    shape.push(view.getUint32(4 + i * 4, true));
  }

  const nElements = shape.reduce((a, b) => a * b, 1);
  const dataByteLength = nElements * info.size;
  const actualDataLength = buffer.byteLength - headerSize;

  if (actualDataLength !== dataByteLength) {
    throw new Error(
      `Data size mismatch: expected ${dataByteLength} bytes, got ${actualDataLength}`
    );
  }

  // Create a typed array view when alignment permits, otherwise copy
  let data: TypedArray;
  if (headerSize % info.size === 0) {
    data = new info.ArrayType(buffer, headerSize, nElements);
  } else {
    const slice = buffer.slice(headerSize, headerSize + dataByteLength);
    data = new info.ArrayType(slice, 0, nElements);
  }

  return { data, shape, dtype };
}
