import { expect, test } from "vitest";
import { ChatLog } from "../src/chat-log";

test("W3: HTML은 글자로만 보인다", () => {
  const root = document.createElement("div");
  const chat = new ChatLog(root);
  const evil = "<img src=x onerror=alert(1)>";
  chat.user(1, evil, true);
  chat.ai(1, evil);
  expect(root.querySelector("img")).toBeNull();
  expect([...root.children].map((c) => c.textContent)).toEqual([evil, evil]);
});

test("같은 턴의 전사는 바꾸고, AI 문장은 더한다", () => {
  const root = document.createElement("div");
  const chat = new ChatLog(root);
  chat.user(1, "안녕", false);
  chat.user(1, "안녕하세요", true);
  chat.ai(1, "하나.");
  chat.ai(1, "둘.");
  expect([...root.children].map((c) => c.textContent)).toEqual(["안녕하세요", "하나. 둘."]);
  expect(root.querySelector(".partial")).toBeNull();
});
