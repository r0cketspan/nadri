import workletUrl from "./mic-worklet.ts?worker&url";

/** 마이크. 16kHz 소리를 512샘플씩 넘긴다. */
export class Mic {
  private constructor(
    private stream: MediaStream,
    private ctx: AudioContext,
  ) {}

  /**
   * 마이크 권한을 받고 소리를 보내기 시작한다.
   * @param onFrame - 조각(16비트 PCM 1024바이트)마다 불린다
   * @returns 켜진 마이크
   * @throws 권한 거부, 마이크 없음 등
   */
  static async open(onFrame: (pcm: ArrayBuffer) => void): Promise<Mic> {
    // 1) 스피커 소리가 다시 들어오지 않게 에코·잡음 제거를 켠다
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    const mic = new Mic(stream, new AudioContext({ sampleRate: 16000 }));
    // 2) 오디오 스레드에서 잘라 받는다
    try {
      await mic.ctx.audioWorklet.addModule(workletUrl);
      const node = new AudioWorkletNode(mic.ctx, "mic", { numberOfOutputs: 0 });
      node.port.onmessage = (e) => onFrame(e.data);
      mic.ctx.createMediaStreamSource(stream).connect(node);
      await mic.ctx.resume();
    } catch (e) {
      mic.close();
      throw e;
    }
    return mic;
  }

  /** 마이크를 끈다. */
  close(): void {
    this.stream.getTracks().forEach((t) => t.stop());
    void this.ctx.close();
  }
}
