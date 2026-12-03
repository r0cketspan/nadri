/** 서버가 받는 소리 조각 크기 (16kHz에서 32ms) */
export const FRAME_SAMPLES = 512;

/** 마이크 소리를 512샘플씩 잘라 16비트 정수로 바꾼다. */
export class Chunker {
  private frame = new Int16Array(FRAME_SAMPLES);
  private filled = 0;

  /**
   * @param onFrame - 조각이 찰 때마다 새 배열로 불린다
   */
  constructor(private onFrame: (frame: Int16Array<ArrayBuffer>) => void) {}

  /**
   * 소리를 더한다.
   * @param input - -1~1 실수 소리 (범위를 넘으면 자름)
   */
  push(input: Float32Array): void {
    for (const value of input) {
      this.frame[this.filled++] = Math.round(Math.max(-1, Math.min(1, value)) * 32767);
      if (this.filled === FRAME_SAMPLES) {
        this.onFrame(this.frame);
        this.frame = new Int16Array(FRAME_SAMPLES);
        this.filled = 0;
      }
    }
  }
}
