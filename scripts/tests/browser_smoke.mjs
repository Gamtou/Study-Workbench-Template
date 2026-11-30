import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, realpath, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = fileURLToPath(new URL("../../", import.meta.url));
const browserPath = [
  process.env.WORKBENCH_BROWSER,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome",
].find(path => path && existsSync(path));

async function waitFor(check, label) {
  const deadline = Date.now() + 10000;
  while (Date.now() < deadline) {
    try {
      const result = await check();
      if (result) return result;
    } catch (error) {
      if (!["ENOENT", "ECONNREFUSED", "EBUSY"].includes(error.code || error.cause?.code)) throw error;
    }
    await new Promise(resolve => setTimeout(resolve, 70));
  }
  throw Error(label);
}

function stop(child) {
  if (child.exitCode !== null || child.signalCode !== null) return Promise.resolve();
  return new Promise(resolve => {
    child.once("exit", resolve);
    child.kill();
  });
}

async function connect(port) {
  const response = await fetch("http://127.0.0.1:" + port + "/json/list");
  const tabs = await response.json();
  const socket = new WebSocket(tabs.find(tab => tab.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
  });
  const pending = new Map();
  const exceptions = [];
  let id = 0;
  socket.addEventListener("message", event => {
    const message = JSON.parse(event.data);
    if (message.method === "Runtime.exceptionThrown") {
      exceptions.push(message.params.exceptionDetails.exception?.description || message.params.exceptionDetails.text);
    }
    if (!pending.has(message.id)) return;
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(Error(message.error.message));
    else resolve(message.result);
  });
  function cdp(method, params = {}) {
    return new Promise((resolve, reject) => {
      pending.set(++id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async function run(fn, ...args) {
    const expression = "(" + fn + ")(..." + JSON.stringify(args) + ")";
    const value = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (value.exceptionDetails) throw Error(value.exceptionDetails.exception?.description || value.exceptionDetails.text);
    return value.result.value;
  }
  await cdp("Page.enable");
  await cdp("Runtime.enable");
  return { cdp, run, exceptions, close: () => socket.close() };
}

test("模块导航、阅读配置、自测、跨设备状态与离线回归", { timeout: 55000 }, async () => {
  assert.ok(browserPath, "请设置 WORKBENCH_BROWSER 指向本机 Edge、Chrome 或 Chromium");
  const temp = await mkdtemp(join(tmpdir(), "study-workbench-test-"));
  const python = process.env.WORKBENCH_PYTHON || (process.platform === "win32" ? "python" : "python3");
  const server = spawn(python, ["scripts/server.py", "--port", "0"], {
    cwd: root, env: { ...process.env, SWB_STATE_PATH: join(temp, "state.json"), PYTHONUTF8: "1" }, windowsHide: true,
  });
  const profile = join(temp, "profile");
  const browser = spawn(browserPath, [
    "--headless=new", "--remote-debugging-port=0", "--no-first-run", "--disable-background-networking",
    "--window-size=1440,1000", "--user-data-dir=" + profile, "about:blank",
  ], { windowsHide: true });
  let devtools;
  try {
    const origin = await new Promise((resolve, reject) => {
      server.once("error", reject);
      server.once("exit", code => reject(Error("测试服务退出 " + code)));
      server.stdout.on("data", text => {
        const match = /http:\/\/127\.0\.0\.1:\d+/.exec(String(text));
        if (match) resolve(match[0]);
      });
    });
    const port = await waitFor(async () => (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split(/\r?\n/)[0], "浏览器未启动");
    devtools = await connect(port);
    const { cdp, run, exceptions } = devtools;
    async function navigate(hash, selector) {
      await cdp("Page.navigate", { url: origin + "/index.html" + hash });
      await waitFor(() => run((h, el) => location.hash === h && !!document.querySelector(el), hash, selector), hash);
    }

    await cdp("Page.navigate", { url: origin + "/manifest.webmanifest" });
    await waitFor(() => run(() => location.pathname === "/manifest.webmanifest" && document.readyState === "complete"), "清单打开");
    await run(async () => { await caches.open("another-app-cache"); });
    await navigate("#/", ".home");
    assert.equal(await run(() => document.querySelector("#appVersion").textContent), "v1.1.0");
    assert.equal(await run(() => document.querySelectorAll(".lh-course").length), 2);

    await run(() => document.querySelector('.lh-course[data-letter="D2"]').click());
    await waitFor(() => run(() => location.hash.endsWith("/D2") && !!document.querySelector("#cards [data-id='unit_02_n01']")), "多字符模块链接");
    assert.equal(await run(() => document.querySelector("#cards [data-id='unit_01_n01']")), null);
    assert.match(await run(() => document.querySelector("#cards .group-label").textContent), /DEMO02/);
    await navigate("#/item/unit_02_n01", '#reader [data-lang="side"]');
    await run(() => document.querySelector('#reader [data-lang="side"]').click());
    await waitFor(() => run(() => !!document.querySelector("#reader .article.side")), "双栏阅读");
    await navigate("#/item/unit_01_n02", "#reader .code-card");
    assert.equal(await run(() => !!document.querySelector("#reader .cloze-bar, #reader mark.hl-red, #reader .mission-clear-box, #reader .tips")), false);
    assert.equal(await run(() => !!document.querySelector("#reader .code-copy-btn")), true);
    await navigate("#/item/unit_02_n01", "#reader .article.side");

    const quiz = "#/item/unit_01_quiz";
    await navigate(quiz, "#quiz-hub-unit_01_quiz");
    assert.deepEqual(await run(() => [...document.querySelectorAll(".quiz-hub-tabs button")].map(button => button.dataset.tab)), ["bucket", "sm", "qz"]);
    await run(() => window.switchQuizTab("unit_01_quiz", "qz"));
    assert.equal(await run(() => document.querySelector(".quiz-hub-tabs .active").dataset.tab), "bucket");
    const update = await fetch(origin + "/api/state", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ state: {
        version: 1, notes: { unit_01_quiz: { v: "来自另一客户端", ts: Date.now() } },
        course_prog: { pass_unit_01_quiz_bucket: { v: true, ts: Date.now() } },
      } }),
    });
    assert.equal(update.status, 200);
    await waitFor(async () => {
      const moved = await run(() => document.querySelector(".quiz-hub-tabs .active")?.dataset.tab === "sm");
      if (!moved) await run(() => document.querySelector('[data-act="sync-now"]')?.click());
      return moved;
    }, "同步后关卡解锁");
    assert.equal(await run(() => document.querySelector("#noteArea").value), "来自另一客户端");
    assert.equal(await run(() => getCourseProgress().pass_unit_01_quiz_bucket), true);
    await run(() => {
      const uid = "unit_01_quiz";
      const items = SBL_COURSE_DB.items.find(item => item.id === uid).interactive;
      for (const scenario of items.scenario_matches) answerScenarioMatch(uid, scenario.id, scenario.options.find(option => option.is_correct).id);
      document.querySelector(".quiz-gate-btn.ready").click();
      for (const quiz of items.quizzes) answerCourseQuiz(uid, quiz.id, quiz.answer);
    });
    assert.equal(await run(() => !!document.querySelector("[data-quiz-master-btn].done")), true);
    await run(() => redoQuizAll("unit_01_quiz"));
    assert.equal(await run(() => document.querySelector(".quiz-hub-tabs .active").dataset.tab), "bucket");

    await waitFor(() => run(() => !!navigator.serviceWorker.controller), "Service Worker 激活");
    assert.ok(await run(async () => (await caches.keys()).includes("another-app-cache")));
    await cdp("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await cdp("Network.enable");
    await cdp("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0 });
    await run(() => { window.beforeReload = true; });
    await cdp("Page.reload");
    await waitFor(() => run(() => !window.beforeReload && !!document.querySelector("#quiz-hub-unit_01_quiz")), "移动窄屏离线重开");
    assert.equal(await run(() => document.documentElement.scrollWidth <= window.innerWidth), true);

    await cdp("Network.emulateNetworkConditions", { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
    await cdp("Page.addScriptToEvaluateOnNewDocument", { source: [
      "Object.defineProperty(window, 'WORKBENCH_CONFIG', { configurable: true, set(value) {",
      "  Object.assign(value.reading_defaults, { enable_cloze_bar: true, enable_exam_sections: true });",
      "  value.quiz.enable_flashcards = true;",
      "  Object.defineProperty(window, 'WORKBENCH_CONFIG', { value, configurable: true });",
      "} });",
    ].join("\n") });
    await run(() => { window.beforeReload = true; });
    await cdp("Page.reload");
    await waitFor(() => run(() => !window.beforeReload && !!document.querySelector('.quiz-hub-tabs [data-tab="fc"]')), "兼容四关及历史闪卡");
    await navigate("#/item/unit_01_n01", "#reader .cloze-bar");
    assert.equal(await run(() => !!document.querySelector("#reader mark.hl-red, #reader mark.hl-blue")), true);
    assert.equal(await run(() => !!document.querySelector("#reader .mission-clear-box")), true);
    assert.deepEqual(exceptions, []);
  } finally {
    devtools?.close();
    await Promise.all([stop(browser), stop(server)]);
    const testDir = await realpath(temp);
    assert.equal(dirname(testDir), await realpath(tmpdir()));
    await rm(testDir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  }
});
