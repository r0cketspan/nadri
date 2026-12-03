import { beforeEach, expect, test, vi } from "vitest";
import { Player } from "../src/player";

/** 재생 예약을 기록하는 가짜 AudioContext */
class FakeCtx {
  currentTime = 1;
  sampleRate = 10;
  destination = {};
  sources: { at: number; onended: () => void }[] = [];
  /** 가짜 소리 */
  createBuffer(_: number, length: number) {
    return { duration: length / this.sampleRate, getChannelData: () => new Float32Array(length) };
  }
  /** 가짜 재생기 */
  createBufferSource() {
    const source = { at: -1, onended: () => {}, connect() {}, start(at: number) { source.at = at; } };
    this.sources.push(source);
    return source;
  }
  close() {}
}

/** 머리글 + n샘플 */
function frame(turn: number, seq: number, n: number): ArrayBuffer {
  const data = new ArrayBuffer(8 + n * 2);
  new DataView(data).setUint32(0, turn);
  new DataView(data).setUint32(4, seq);
  return data;
}

let ctx: FakeCtx;
let played: unknown[][];
let player: Player;

beforeEach(() => {
  vi.useFakeTimers();
  ctx = new FakeCtx();
  played = [];
  player = new Player(ctx as unknown as AudioContext, (...args) => played.push(args));
});

test("W2: 조각을 이어 붙이고 문장마다 시작과 끝을 알린다", () => {
  for (const data of [frame(1, 1, 2), frame(1, 1, 3), frame(1, 1, 0), frame(1, 2, 2), frame(1, 2, 0)]) player.push(data);
  // 1.0초부터 0.2초, 0.3초, 0.2초가 이어진다
  ctx.sources.forEach((s, i) => expect(s.at).toBeCloseTo([1, 1.2, 1.5][i]));
  vi.advanceTimersByTime(1);
  expect(played).toEqual([[1, 1, "start"]]);
  ctx.sources[0].onended();
  ctx.sources[1].onended();
  expect(played.at(-1)).toEqual([1, 1, "end"]);
  vi.advanceTimersByTime(500);
  ctx.sources[2].onended();
  expect(played.slice(2)).toEqual([[1, 2, "start"], [1, 2, "end"]]);
});

test("W2: 끝 표시가 늦으면 그때 끝을 알린다", () => {
  player.push(frame(1, 1, 2));
  ctx.sources[0].onended();
  expect(played).toEqual([]);
  player.push(frame(1, 1, 0));
  expect(played).toEqual([[1, 1, "end"]]);
});

test("닫은 뒤에는 알리지 않는다", () => {
  player.push(frame(1, 1, 2));
  player.push(frame(1, 1, 0));
  player.close();
  vi.advanceTimersByTime(1000);
  ctx.sources[0].onended();
  expect(played).toEqual([]);
});
