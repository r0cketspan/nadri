import { expect, test, type Page, type WebSocketRoute } from "@playwright/test";

/** 브라우저가 가짜 서버로 보낸 것 */
interface FakeServer {
  ws: WebSocketRoute | null;
  json: { type: string; event?: string }[];
  audioSizes: Set<number>;
}

/**
 * 가짜 음성 서버를 끼운다.
 * @param page - 화면
 * @param first - 접속하면 바로 보낼 메시지
 */
async function fakeServer(page: Page, first: object): Promise<FakeServer> {
  const server: FakeServer = { ws: null, json: [], audioSizes: new Set() };
  await page.routeWebSocket("**/ws", (ws) => {
    server.ws = ws;
    ws.onMessage((m) => {
      if (typeof m === "string") server.json.push(JSON.parse(m));
      else server.audioSizes.add(m.length);
    });
    ws.send(JSON.stringify(first));
  });
  return server;
}

/** JSON 하나를 화면으로 보낸다. */
const send = (server: FakeServer, msg: object) => server.ws!.send(JSON.stringify(msg));
const READY = { type: "ready", sample_rate: 44100 };
const types = (server: FakeServer) => server.json.map((m) => m.type + (m.event ? `:${m.event}` : ""));

test("W4: 시작 → 누르기 → 글 표시와 재생 → 종료", async ({ page }) => {
  const server = await fakeServer(page, READY);
  await page.goto("/");
  await expect(page.getByRole("button")).toHaveText(["시작"]);
  await page.getByRole("button", { name: "시작" }).click();

  // 1) 누르고 창 밖에서 떼기
  const ptt = page.getByRole("button", { name: "누르고 말하기" });
  await ptt.hover();
  await page.mouse.down();
  await expect.poll(() => [...server.audioSizes]).toEqual([1024]);
  await page.mouse.move(-50, -50);
  await page.mouse.up();
  await expect.poll(() => types(server)).toEqual(["start", "ptt_down", "ptt_up"]);

  // 2) 글과 소리 받기
  send(server, { type: "state", value: "speaking" });
  send(server, { type: "transcript", turn: 1, text: "안녕하세요.", final: true });
  send(server, { type: "say", turn: 1, seq: 1, text: "반가워요." });
  const head = Buffer.alloc(8);
  head.writeUInt32BE(1, 0);
  head.writeUInt32BE(1, 4);
  server.ws!.send(Buffer.concat([head, Buffer.alloc(8820)]));
  server.ws!.send(head);
  await expect(page.locator("#state")).toHaveText("말하는 중");
  await expect(page.locator(".bubble")).toHaveText(["안녕하세요.", "반가워요."]);
  await expect.poll(() => types(server).slice(3)).toEqual(["played:start", "played:end"]);

  // 3) 종료
  await page.getByRole("button", { name: "종료" }).click();
  await expect.poll(() => types(server).at(-1)).toBe("stop");
  await expect(page.getByRole("button")).toHaveText(["시작"]);
  await expect(page.locator("#notice")).toHaveText("");
});

test("W5: 마이크 거부", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException("", "NotAllowedError"));
  });
  await page.goto("/");
  await page.getByRole("button", { name: "시작" }).click();
  await expect(page.locator("#notice")).toHaveText("마이크를 쓸 수 없어요. 브라우저에서 허용해 주세요.");
  await expect(page.getByRole("button", { name: "시작" })).toBeEnabled();
});

test("W5: 준비 중 안내, 연결 끊김, 다시 시작", async ({ page }) => {
  const server = await fakeServer(page, { type: "loading" });
  await page.goto("/");
  await page.getByRole("button", { name: "시작" }).click();
  await expect(page.locator("#notice")).toHaveText("준비 중이에요. 잠시만 기다려 주세요.");
  send(server, READY);
  await expect(page.getByRole("button", { name: "누르고 말하기" })).toBeVisible();
  await server.ws!.close();
  await expect(page.locator("#notice")).toHaveText("연결이 끊겼어요.");
  await page.getByRole("button", { name: "다시 시작" }).click();
  await expect(page.locator("#notice")).toHaveText("준비 중이에요. 잠시만 기다려 주세요.");
});

test("W5: 다른 창에서 접속", async ({ page }) => {
  const server = await fakeServer(page, READY);
  await page.goto("/");
  await page.getByRole("button", { name: "시작" }).click();
  await expect(page.getByRole("button", { name: "종료" })).toBeVisible();
  send(server, { type: "end", reason: "replaced" });
  await expect(page.locator("#notice")).toHaveText("다른 창에서 통화를 시작했어요.");
});

for (const [width, expected] of [[1280, 480], [390, 390]]) {
  test(`W6: 폭 ${width}에서 화면 폭 ${expected}, 논문 링크`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/");
    const box = (await page.locator("#app").boundingBox())!;
    expect(box.width).toBe(expected);
    expect(box.x).toBe((width - expected) / 2);
    await expect(page.locator('a[href="https://arxiv.org/abs/2609.19334"]')).toBeInViewport();
  });
}
