// AI-assisted tests of the actual SDK login flow with fake credentials and fetch only.
import assert from "node:assert/strict";
import test from "node:test";
import { sm2 } from "sm-crypto";
import { CookieJar } from "@robertying/thu-learn-lib/cookies";
import { main, readSaved } from "./saved-reader.mjs";

const credential = { username: "fake-user", password: "fake-password", fingerPrint: "fake-fingerprint" };
const publicKey = sm2.generateKeyPairHex().publicKey;
const semester = { message: "success", result: {
  id: "semester_1", xnxq: "2026-2027-1", kssj: "2026-09-01", jssj: "2027-01-31",
} };

function oldAuth() {
  const jar = new CookieJar();
  jar.setCookieSync("JSESSIONID=old-session; Path=/; Secure", "https://learn.tsinghua.edu.cn");
  return { credential: { ...credential }, session: { cookie_jar: jar.toJSON(), csrf_token: "old-token" } };
}

function platform(t, { expire = false, refused, network = false, missingList = false, truncated = false,
  ticketMissing = false, roamingFailure = false, persistentlyExpired = false } = {}) {
  const calls = [];
  let loggedIn = false;
  t.mock.method(globalThis, "fetch", async (input, init) => {
    const url = new URL(input);
    calls.push(url);
    assert.ok(["id.tsinghua.edu.cn", "learn.tsinghua.edu.cn"].includes(url.hostname));
    if (network) throw new Error("fake-password fake-fingerprint private-network-diagnostic");
    if (url.hostname === "id.tsinghua.edu.cn") {
      if (url.pathname.includes("/auth/login/form/")) {
        return new Response(`<span id="sm2publicKey">${publicKey}</span>`);
      }
      assert.ok(url.pathname.endsWith("/auth/login/check"));
      assert.equal(init.method, "POST");
      assert.equal(init.body.get("i_user"), credential.username);
      assert.equal(init.body.get("fingerPrint"), credential.fingerPrint);
      assert.ok(init.body.get("i_pass").startsWith("04"));
      assert.notEqual(init.body.get("i_pass"), credential.password);
      if (refused === "password") return new Response('<form id="theform"><input id="i_pass"></form>');
      if (refused === "device") return new Response("二次认证 fake-private-response");
      if (refused === "device-script") {
        return new Response('<html><script src="/v2/dist/doubleauth/doubleAuth.bundle.js?v=fake-private-value"></script></html>');
      }
      if (refused === "device-text") return new Response("本次登录需要进行二次验证 fake-private-response");
      if (ticketMissing) return new Response("fake-private-response without an authentication ticket");
      return new Response('<a href="https://learn.tsinghua.edu.cn/roam?ticket=fake-ticket">go</a>');
    }
    if (url.pathname.endsWith("j_spring_security_thauth_roaming_entry")) {
      // Since 2026-12-08 the former /b/ entry rejects before checking the ticket.
      if (url.pathname === "/b/j_spring_security_thauth_roaming_entry") {
        return new Response("fake-private-response", { status: 403 });
      }
      assert.equal(url.pathname, "/f/j_spring_security_thauth_roaming_entry");
      if (roamingFailure) return new Response("fake-private-response", {
        status: typeof roamingFailure === "number" ? roamingFailure : 503,
      });
      loggedIn = true;
      assert.equal(url.searchParams.get("ticket"), "fake-ticket");
      const response = new Response("ok", { headers: { "set-cookie": "JSESSIONID=fresh-session; Path=/; Secure; HttpOnly" } });
      Object.defineProperty(response, "url", { value: url.href });
      return response;
    }
    if (url.pathname === "/f/wlxt/index/course/student/") {
      return new Response('<a href="/course?x=1&_csrf=fresh-token">course</a>');
    }
    if (expire && (!loggedIn || persistentlyExpired)) return new Response(null, { status: 403 });
    assert.equal(url.searchParams.get("_csrf"), loggedIn ? "fresh-token" : "old-token");
    assert.equal(new Headers(init.headers).get("cookie"), loggedIn ? "JSESSIONID=fresh-session" : "JSESSIONID=old-session");
    if (url.pathname.endsWith("/getCurrentAndNextSemester")) return Response.json(semester);
    if (url.pathname.includes("/loadCourseBySemesterId/")) {
      return Response.json({ message: "success", resultList: [{
        wlkcid: "course_1", zywkcm: "代数-1", kcm: "代数-1", ywkcm: "Algebra I", kxh: 1,
      }] });
    }
    const endpoint = url.pathname.split("/").at(-1);
    assert.ok(["zyListWj", "zyListYjwg", "zyListYpg", "yxzylist"].includes(endpoint));
    assert.deepEqual(JSON.parse(init.body.get("aoData")), [{ name: "wlkcid", value: "course_1" }]);
    if (missingList && endpoint === "zyListYpg") return Response.json({ result: "success", object: {} });
    return Response.json({ result: "success", object: { aaData: endpoint === "zyListWj" ? [{
      zyid: "hw_1", xszyid: "student_hw_1", wlkcid: "course_1", bt: "代数", jzsj: "2026-12-08 23:59",
    }] : [], iTotalDisplayRecords: endpoint === "zyListWj" ? (truncated ? "2" : "1") : "0" } });
  });
  return calls;
}

test("valid cached login reuses cookies without calling the credential login endpoints", async (t) => {
  const calls = platform(t);
  const auth = oldAuth(), original = structuredClone(auth);
  const result = await readSaved("courses", auth);
  assert.deepEqual(result.data, { semester_id: "semester_1", courses: [{ course_id: "course_1", english_name: "Algebra I" }] });
  assert.equal(calls.length, 2);
  assert.deepEqual(auth, original);
  assert.equal(result.credential, undefined);
});

test("expired cached login uses one real SDK SSO login and returns refreshed cookies and token", async (t) => {
  const calls = platform(t, { expire: true });
  const result = await readSaved("courses", oldAuth());
  assert.equal(result.session.csrf_token, "fresh-token");
  assert.equal(CookieJar.fromJSON(result.session.cookie_jar).getCookieStringSync("https://learn.tsinghua.edu.cn"), "JSESSIONID=fresh-session");
  assert.equal(calls.filter((url) => url.pathname.endsWith("/auth/login/check")).length, 1);
  assert.equal(calls.filter((url) => url.pathname.endsWith("/getCurrentAndNextSemester")).length, 2);
  assert.equal(calls.filter((url) => url.pathname === "/f/j_spring_security_thauth_roaming_entry").length, 1);
  assert.equal(calls.filter((url) => url.pathname === "/b/j_spring_security_thauth_roaming_entry").length, 0);
});

test("parallel expired homework lists share one SSO login and keep the homework field contract", async (t) => {
  const calls = platform(t, { expire: true });
  const result = await readSaved("homeworks", oldAuth(), "course_1");
  assert.deepEqual(result.data, [{ baseId: "hw_1", title: "代数", deadline: "2026-12-08T23:59:00+08:00" }]);
  assert.equal(calls.filter((url) => url.pathname.endsWith("/auth/login/check")).length, 1);
});

test("initial login verifies the session before returning anything for storage", async (t) => {
  const calls = platform(t);
  const result = await readSaved("login", { credential });
  assert.equal(result.data, true);
  assert.equal(result.session.csrf_token, "fresh-token");
  assert.ok(calls.some((url) => url.pathname.endsWith("/getCurrentAndNextSemester")));
});

test("missing ordinary homework data fails the saved-reader protocol without returning a session", async (t) => {
  const calls = platform(t, { missingList: true });
  const output = [];
  t.mock.method(console, "log", (value) => output.push(value));
  assert.equal(await main(["homeworks", "course_1"], () => JSON.stringify(oldAuth())), 1);
  assert.deepEqual(JSON.parse(output[0]), {
    error: "Saved-login request failed.", reason: "INCOMPLETE_HOMEWORK_LIST",
    homework_list: "zyListYpg", check: "aaData",
  });
  assert.equal(output.length, 1);
  assert.equal(calls.length, 4);
});

test("a truncated list after reauthentication returns no data or refreshed session", async (t) => {
  const calls = platform(t, { expire: true, truncated: true });
  const output = [], errors = [];
  t.mock.method(console, "log", (value) => output.push(value));
  t.mock.method(console, "error", (value) => errors.push(value));
  assert.equal(await main(["homeworks", "course_1"], () => JSON.stringify(oldAuth())), 1);
  assert.deepEqual(output.map((value) => JSON.parse(value)), [{
    error: "Saved-login request failed.", reason: "INCOMPLETE_HOMEWORK_LIST",
    homework_list: "zyListWj", check: "aaData.length",
  }]);
  assert.deepEqual(errors, []);
  assert.equal(calls.filter((url) => url.pathname.endsWith("/auth/login/check")).length, 1);
});

for (const [options, reason] of [
  [{ expire: true, refused: "password" }, "BAD_CREDENTIAL"],
  [{ expire: true, refused: "device" }, "DEVICE_NOT_TRUSTED"],
  [{ expire: true, refused: "device-script" }, "DEVICE_NOT_TRUSTED"],
  [{ expire: true, refused: "device-text" }, "DEVICE_NOT_TRUSTED"],
  [{ network: true }, "NETWORK_ERROR"],
  [{ expire: true, ticketMissing: true }, "ERROR_FETCH_FROM_ID"],
  [{ expire: true, roamingFailure: true }, "ERROR_ROAMING"],
  [{ expire: true, persistentlyExpired: true }, "NOT_LOGGED_IN"],
]) {
  test(`failure ${reason} is allowlisted without credentials or a raw cause`, async (t) => {
    const calls = platform(t, options);
    const output = [], errors = [];
    t.mock.method(console, "log", (value) => output.push(value));
    t.mock.method(console, "error", (value) => errors.push(value));
    assert.equal(await main(["courses"], () => JSON.stringify(oldAuth())), 1);
    assert.deepEqual(JSON.parse(output[0]), {
      error: "Saved-login request failed.", reason, ...(reason === "ERROR_ROAMING" ? { http_status: 503 } : {}),
    });
    assert.equal(output.length, 1);
    assert.deepEqual(errors, []);
    assert.ok(!output[0].includes("fake-"));
    assert.ok(calls.filter((url) => url.pathname.endsWith("/auth/login/check")).length <= 1);
  });
}

test("roaming rejection exposes only its HTTP status and never retries the authentication", async (t) => {
  const calls = platform(t, { expire: true, roamingFailure: 403 });
  const output = [];
  t.mock.method(console, "log", (value) => output.push(value));
  assert.equal(await main(["homeworks", "course_1"], () => JSON.stringify(oldAuth())), 1);
  assert.deepEqual(output.map((value) => JSON.parse(value)), [{
    error: "Saved-login request failed.", reason: "ERROR_ROAMING", http_status: 403,
  }]);
  assert.equal(calls.filter((url) => url.pathname.endsWith("/auth/login/check")).length, 1);
  assert.equal(calls.filter((url) => url.pathname.endsWith("j_spring_security_thauth_roaming_entry")).length, 1);
  assert.ok(!output[0].includes("fake-"));
});

for (const [status, reason] of [[200, "INVALID_RESPONSE"], [502, "UNEXPECTED_STATUS"]]) {
  test(`unexpected platform response returns ${reason} without response contents`, async (t) => {
    let calls = 0;
    t.mock.method(globalThis, "fetch", async () => {
      calls += 1;
      return new Response("fake-private-response _csrf=fake-private-token", { status });
    });
    const output = [], errors = [];
    t.mock.method(console, "log", (value) => output.push(value));
    t.mock.method(console, "error", (value) => errors.push(value));
    assert.equal(await main(["courses"], () => JSON.stringify(oldAuth())), 1);
    assert.deepEqual(output.map((value) => JSON.parse(value)), [{ error: "Saved-login request failed.", reason }]);
    assert.deepEqual(errors, []);
    assert.equal(calls, 1, "must not add login retries for an unrecognized response");
    assert.ok(!output[0].includes("fake-private"));
  });
}

test("invalid JSON and arguments never expose input and do not make requests", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => { calls += 1; throw new Error("unexpected"); });
  const output = [];
  t.mock.method(console, "log", (value) => output.push(value));
  assert.equal(await main(["courses"], () => "fake-password {"), 1);
  assert.equal(await main(["homeworks", " "], () => { throw new Error("must not read"); }), 2);
  assert.ok(!output.join("").includes("fake-password"));
  assert.equal(calls, 0);
});
