import { ChatLog } from "./chat-log";
import { Mic } from "./mic";
import { Player } from "./player";

/** 서버가 보내는 JSON 메시지 */
type ServerMessage =
  | { type: "loading" }
  | { type: "ready"; sample_rate: number }
  | { type: "state"; value: string }
  | { type: "transcript"; turn: number; text: string; final: boolean }
  | { type: "say"; turn: number; seq: number; text: string }
  | { type: "error"; message: string }
  | { type: "end"; reason: string };

const STATE_TEXT: Record<string, string> = {
  idle: "대기 중",
  listening: "듣는 중",
  thinking: "생각 중",
  speaking: "말하는 중",
};
const LOADING = "준비 중이에요. 잠시만 기다려 주세요.";
const MIC_DENIED = "마이크를 쓸 수 없어요. 브라우저에서 허용해 주세요.";
const DISCONNECTED = "연결이 끊겼어요.";
const REPLACED = "다른 창에서 통화를 시작했어요.";

/** id로 화면 요소를 찾는다. */
const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const startButton = byId<HTMLButtonElement>("start");
const pttButton = byId<HTMLButtonElement>("ptt");
const stopButton = byId<HTMLButtonElement>("stop");
const stateText = byId("state");
const notice = byId("notice");
const chat = new ChatLog(byId("log"));

/** 통화 하나. 마이크·연결·재생을 함께 열고 함께 닫는다. */
class Call {
  private ws: WebSocket;
  private player: Player | null = null;
  private ready = false;
  private closed = false;

  /**
   * @param mic - 켜진 마이크
   */
  constructor(private mic: Mic) {
    this.ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
    this.ws.binaryType = "arraybuffer";
    this.ws.onmessage = (e) => {
      if (this.closed) return;
      if (e.data instanceof ArrayBuffer) this.player?.push(e.data);
      else this.onMessage(JSON.parse(e.data));
    };
    this.ws.onclose = () => this.close(DISCONNECTED);
  }

  /**
   * 마이크 소리 조각을 보낸다. 준비 전이면 버린다.
   * @param pcm - 16비트 PCM 1024바이트
   */
  sendAudio(pcm: ArrayBuffer): void {
    if (this.ready && this.ws.readyState === WebSocket.OPEN) this.ws.send(pcm);
  }

  /**
   * JSON 메시지를 보낸다.
   * @param msg - 보낼 내용
   */
  send(msg: object): void {
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(msg));
  }

  /**
   * 통화를 끝내고 처음 화면으로 돌아간다. 여러 번 불려도 처음 이유만 보여 준다.
   * @param reason - 화면에 보여 줄 이유. 빈 글이면 사용자가 직접 끝낸 것
   */
  close(reason: string): void {
    if (this.closed) return;
    this.closed = true;
    // 1) 연결·마이크·재생을 닫는다
    this.send({ type: "stop" });
    this.ws.close();
    this.mic.close();
    this.player?.close();
    call = null;
    // 2) 처음 화면
    showIdleScreen(reason);
    startButton.textContent = reason ? "다시 시작" : "시작";
  }

  /** 서버 메시지 하나를 처리한다. 모르는 것은 무시한다. */
  private onMessage(msg: ServerMessage): void {
    switch (msg.type) {
      case "loading":
        notice.textContent = LOADING;
        break;
      case "ready":
        this.begin(msg.sample_rate);
        break;
      case "state":
        stateText.textContent = STATE_TEXT[msg.value] ?? "";
        if (msg.value === "listening") notice.textContent = "";
        break;
      case "transcript":
        chat.user(msg.turn, msg.text, msg.final);
        break;
      case "say":
        chat.ai(msg.turn, msg.text);
        break;
      case "error":
        notice.textContent = msg.message;
        break;
      case "end":
        this.close(msg.reason === "replaced" ? REPLACED : DISCONNECTED);
        break;
    }
  }

  /** 재생을 준비하고 말하기 버튼을 보여 준다. */
  private begin(sampleRate: number): void {
    const ctx = new AudioContext({ sampleRate });
    void ctx.resume();
    this.player = new Player(ctx, (turn, seq, event) => this.send({ type: "played", turn, seq, event }));
    this.ready = true;
    this.send({ type: "start" });
    notice.textContent = "";
    stateText.textContent = STATE_TEXT.idle;
    startButton.hidden = true;
    pttButton.hidden = stopButton.hidden = false;
  }
}

let call: Call | null = null;
let pressed = false;

/**
 * 시작 버튼만 있는 화면을 보여 준다.
 * @param message - 안내 글
 */
function showIdleScreen(message: string): void {
  notice.textContent = message;
  stateText.textContent = "";
  startButton.hidden = startButton.disabled = false;
  pttButton.hidden = stopButton.hidden = true;
  pressed = false;
  pttButton.classList.remove("down");
}

startButton.onclick = async () => {
  startButton.disabled = true;
  notice.textContent = "";
  try {
    const mic = await Mic.open((pcm) => call?.sendAudio(pcm));
    chat.clear();
    call = new Call(mic);
  } catch {
    showIdleScreen(MIC_DENIED);
  }
};

stopButton.onclick = () => call?.close("");

pttButton.onpointerdown = (e) => {
  // 창 밖에서 손을 떼도 알 수 있게 붙잡는다
  pttButton.setPointerCapture(e.pointerId);
  pressed = true;
  pttButton.classList.add("down");
  call?.send({ type: "ptt_down" });
};

// 떼기·취소·붙잡기 풀림 모두 이 사건으로 끝난다
pttButton.onlostpointercapture = () => {
  if (!pressed) return;
  pressed = false;
  pttButton.classList.remove("down");
  call?.send({ type: "ptt_up" });
};
