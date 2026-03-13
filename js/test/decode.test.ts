import * as fs from "fs";
import * as path from "path";
import { decode } from "../src/decode";

const CONFORMANCE_DIR = path.join(__dirname, "..", "..", "conformance");
const FIXTURES_DIR = path.join(CONFORMANCE_DIR, "fixtures");
const VECTORS_PATH = path.join(CONFORMANCE_DIR, "vectors.json");

interface Vector {
  file: string;
  dtype: number;
  shape: number[];
  values: number[];
}

function loadVectors(): Vector[] {
  return JSON.parse(fs.readFileSync(VECTORS_PATH, "utf-8"));
}

// Map dtype codes to byte sizes for encoding
const DTYPE_SIZE: Record<number, number> = {
  1: 1,
  2: 2,
  3: 4,
  4: 1,
  5: 2,
  6: 4,
  7: 4,
  8: 8,
};

describe("decode", () => {
  let vectors: Vector[];

  beforeAll(() => {
    vectors = loadVectors();
  });

  test("conformance: decode each fixture matches manifest", () => {
    for (const vec of vectors) {
      const filepath = path.join(FIXTURES_DIR, vec.file);
      const raw = fs.readFileSync(filepath);
      const buf = raw.buffer.slice(
        raw.byteOffset,
        raw.byteOffset + raw.byteLength
      );

      const result = decode(buf);

      expect(result.dtype).toBe(vec.dtype);
      expect(result.shape).toEqual(vec.shape);

      const actual = Array.from(result.data as any);
      expect(actual.length).toBe(vec.values.length);

      for (let i = 0; i < vec.values.length; i++) {
        if (vec.dtype === 7) {
          // f32: limited precision
          expect(actual[i]).toBeCloseTo(vec.values[i], 5);
        } else {
          expect(actual[i]).toBe(vec.values[i]);
        }
      }
    }
  });

  test("throws on short buffer", () => {
    const buf = new ArrayBuffer(2);
    expect(() => decode(buf)).toThrow("too short");
  });

  test("throws on unknown dtype", () => {
    const buf = new ArrayBuffer(4);
    const view = new DataView(buf);
    view.setUint8(0, 99); // invalid dtype
    view.setUint8(1, 0);
    view.setUint16(2, 0, true);
    expect(() => decode(buf)).toThrow("Unknown dtype");
  });

  test("throws on data size mismatch", () => {
    // dtype=7 (f32), ndim=1, flags=0, shape=[2] → expects 8 bytes data, give 4
    const buf = new ArrayBuffer(4 + 4 + 4); // header + shape + only 4 bytes
    const view = new DataView(buf);
    view.setUint8(0, 7);
    view.setUint8(1, 1);
    view.setUint16(2, 0, true);
    view.setUint32(4, 2, true); // shape = [2]
    expect(() => decode(buf)).toThrow("Data size mismatch");
  });

  test("decodes scalar (0D)", () => {
    // dtype=7 (f32), ndim=0, flags=0, no shape, 4 bytes data
    const buf = new ArrayBuffer(4 + 4);
    const view = new DataView(buf);
    view.setUint8(0, 7);
    view.setUint8(1, 0);
    view.setUint16(2, 0, true);
    view.setFloat32(4, 3.14, true);

    const result = decode(buf);
    expect(result.shape).toEqual([]);
    expect(result.dtype).toBe(7);
    expect(result.data[0]).toBeCloseTo(3.14, 5);
  });

  test("decodes empty array", () => {
    // dtype=7 (f32), ndim=1, flags=0, shape=[0], no data
    const buf = new ArrayBuffer(4 + 4);
    const view = new DataView(buf);
    view.setUint8(0, 7);
    view.setUint8(1, 1);
    view.setUint16(2, 0, true);
    view.setUint32(4, 0, true); // shape = [0]

    const result = decode(buf);
    expect(result.shape).toEqual([0]);
    expect(result.data.length).toBe(0);
  });
});
