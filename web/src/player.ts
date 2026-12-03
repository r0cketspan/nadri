/** 문장 하나의 재생 상태 */
interface Sentence {
  turn: number;
  seq: number;
  /** 아직 재생이 끝나지 않은 조각 수 */
  pending: number;
  /** 서버가 이 문장의 소리를 다 보냈는지 */
  complete: boolean;
}

export type PlayedEvent = "start" | "end";

/** 서버가 보낸 소리를 온 순서대로 이어 붙여 재생한다. */
export class Player {
  private nextTime = 0;
  private current: Sentence | null = null;
  private timers = new Set<ReturnType<typeof setTimeout>>();

  /**
   * @param ctx - 서버가 알려 준 샘플레이트로 만든 AudioContext
   * @param onPlayed - 문장의 소리가 실제로 시작하고 끝날 때 불린다
   */
  constructor(
    private ctx: AudioContext,
    private onPlayed: (turn: number, seq: number, event: PlayedEvent) => void,
  ) {}

  /**
   * 서버의 바이너리 메시지를 받는다.
   * @param data - 턴 번호 4바이트 + 문장 번호 4바이트(빅엔디언) + PCM. PCM이 없으면 문장 끝 표시
   */
  push(data: ArrayBuffer): void {
    const head = new DataView(data);
    const turn = head.getUint32(0);
    const seq = head.getUint32(4);
    const first = this.current?.turn !== turn || this.current.seq !== seq;
    if (first) this.current = { turn, seq, pending: 0, complete: false };
    const sentence = this.current!;
    // 1) 문장 끝 표시. 이미 다 재생했으면 바로 알린다
    if (data.byteLength === 8) {
      sentence.complete = true;
      this.notifyIfDone(sentence);
      return;
    }
    // 2) 앞 조각 바로 뒤에 이어 붙인다
    const buffer = this.decode(data);
    const at = Math.max(this.ctx.currentTime, this.nextTime);
    this.nextTime = at + buffer.duration;
    const source = this.ctx.createBufferSource();
    source.buffer = buffer;
    source.connect(this.ctx.destination);
    sentence.pending++;
    source.onended = () => {
      sentence.pending--;
      this.notifyIfDone(sentence);
    };
    source.start(at);
    // 3) 첫 조각의 소리가 날 때 시작을 알린다
    if (first) {
      const timer = setTimeout(() => {
        this.timers.delete(timer);
        this.onPlayed(turn, seq, "start");
      }, (at - this.ctx.currentTime) * 1000);
      this.timers.add(timer);
    }
  }

  /** 재생을 멈추고 더 알리지 않는다. */
  close(): void {
    this.timers.forEach(clearTimeout);
    this.timers.clear();
    this.onPlayed = () => {};
    void this.ctx.close();
  }

  /** 머리글 뒤의 16비트 PCM을 재생할 수 있는 소리로 바꾼다. */
  private decode(data: ArrayBuffer): AudioBuffer {
    const pcm = new Int16Array(data, 8);
    const buffer = this.ctx.createBuffer(1, pcm.length, this.ctx.sampleRate);
    const channel = buffer.getChannelData(0);
    pcm.forEach((v, i) => (channel[i] = v / 32768));
    return buffer;
  }

  /** 소리를 다 받고 다 재생했으면 문장 끝을 알린다. */
  private notifyIfDone(s: Sentence): void {
    if (s.complete && s.pending === 0) this.onPlayed(s.turn, s.seq, "end");
  }
}
