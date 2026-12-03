/** 대화창. 글은 항상 글자로만 넣는다(HTML로 해석하지 않음). */
export class ChatLog {
  private bubbles = new Map<string, HTMLElement>();

  /**
   * @param root - 말풍선을 넣을 곳
   */
  constructor(private root: HTMLElement) {}

  /**
   * 내가 한 말을 보여 준다. 같은 턴이면 글을 바꾼다.
   * @param turn - 턴 번호
   * @param text - 지금까지의 전체 글
   * @param final - 확정된 글인지 (아니면 흐리게)
   */
  user(turn: number, text: string, final: boolean): void {
    const bubble = this.bubble("user", turn);
    bubble.textContent = text;
    bubble.classList.toggle("partial", !final);
    this.scroll();
  }

  /**
   * AI가 한 말에 문장을 더한다.
   * @param turn - 턴 번호
   * @param text - 문장
   */
  ai(turn: number, text: string): void {
    const bubble = this.bubble("ai", turn);
    bubble.textContent = `${bubble.textContent} ${text}`.trim();
    this.scroll();
  }

  /** 새 통화를 위해 비운다(턴 번호가 1부터 다시 시작하므로). */
  clear(): void {
    this.bubbles.clear();
    this.root.replaceChildren();
  }

  /** 그 턴의 말풍선을 찾거나 만든다. */
  private bubble(who: "user" | "ai", turn: number): HTMLElement {
    const key = `${who}-${turn}`;
    let bubble = this.bubbles.get(key);
    if (!bubble) {
      bubble = document.createElement("p");
      bubble.className = `bubble ${who}`;
      this.root.append(bubble);
      this.bubbles.set(key, bubble);
    }
    return bubble;
  }

  /** 맨 아래가 보이게 한다. */
  private scroll(): void {
    this.root.scrollTop = this.root.scrollHeight;
  }
}
