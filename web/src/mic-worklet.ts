import { Chunker } from "./chunker";

// 오디오 스레드에만 있는 이름들 (TypeScript 기본 타입에 없음)
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}
declare function registerProcessor(name: string, processor: new () => AudioWorkletProcessor): void;

/** 마이크 소리를 조각내 화면 스레드로 넘긴다. */
class MicProcessor extends AudioWorkletProcessor {
  private chunker = new Chunker((frame) => this.port.postMessage(frame.buffer, [frame.buffer]));

  /**
   * 오디오 스레드가 128샘플마다 부른다.
   * @param inputs - 첫 입력의 첫 채널만 쓴다
   * @returns 계속 불러 달라는 뜻으로 true
   */
  process(inputs: Float32Array[][]): boolean {
    const channel = inputs[0]?.[0];
    if (channel) this.chunker.push(channel);
    return true;
  }
}

registerProcessor("mic", MicProcessor);
