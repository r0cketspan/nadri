import { expect, test } from "vitest";
import { Chunker } from "../src/chunker";

test("W1: 512샘플씩 자르고 16비트로 바꾼다", () => {
  const frames: Int16Array[] = [];
  const chunker = new Chunker((f) => frames.push(f));
  // 오디오 스레드는 128샘플씩 준다
  for (let i = 0; i < 9; i++) chunker.push(new Float32Array(128).fill(i < 4 ? 0.5 : -2));
  expect(frames.map((f) => f.length)).toEqual([512, 512]);
  expect(frames[0][0]).toBe(16384);
  expect(frames[1][511]).toBe(-32767); // 범위를 넘으면 자른다
  expect(frames[0].byteLength).toBe(1024);
});
