// AI-assisted tests; every response is local and no account is accessed.
import assert from "node:assert/strict";
import test from "node:test";
import { checkedHomeworkFetch, INCOMPLETE_HOMEWORK_LIST } from "./homework-response.mjs";

const origin = "https://learn.tsinghua.edu.cn";
const path = "/b/wlxt/kczy/zy/student/zyListWj";

test("failure details contain only the endpoint and the first failing check", async () => {
  for (const [object, check] of [
    [{ aaData: "fake-private-value" }, "aaData"],
    [{ aaData: [], iTotalDisplayRecords: "fake-private-value" }, "iTotalDisplayRecords"],
    [{ aaData: [], iTotalDisplayRecords: "1" }, "aaData.length"],
  ]) {
    const fetch = checkedHomeworkFetch(async () => Response.json({ result: "success", object }));
    await assert.rejects(fetch(origin + path + "?_csrf=fake-private-token"), (error) => {
      assert.equal(error.reason, INCOMPLETE_HOMEWORK_LIST);
      assert.equal(error.homework_list, "zyListWj");
      assert.equal(error.check, check);
      assert.ok(!JSON.stringify(error).includes("fake-private"));
      assert.ok(!error.stack.includes("fake-private"));
      return true;
    });
  }
});

test("valid arrays including an explicit empty list preserve the original response", async () => {
  for (const rows of [[], [{ zyid: "hw_1" }]]) {
    const data = { result: "success", object: {
      aaData: rows, iTotalDisplayRecords: String(rows.length), extra: "preserved",
    } };
    const response = Response.json(data);
    let calls = 0;
    const init = { method: "POST" };
    const fetch = checkedHomeworkFetch(async (input, options) => {
      calls += 1;
      assert.equal(input, origin + path);
      assert.equal(options, init);
      return response;
    });
    assert.equal(await fetch(origin + path, init), response);
    assert.deepEqual(await response.json(), data);
    assert.equal(calls, 1);
  }
});

test("filtered totals accept integer strings and numbers and ignore the unfiltered total", async () => {
  for (const [total, start] of [["1", "0"], [1, 0]]) {
    const data = { result: "success", object: {
      aaData: [{ zyid: "hw_1" }], iTotalDisplayRecords: total, iDisplayStart: start,
      iTotalRecords: "100", iDisplayLength: "30",
    } };
    const response = Response.json(data);
    assert.equal(await checkedHomeworkFetch(async () => response)(origin + path), response);
    assert.deepEqual(await response.json(), data);
  }
});

test("a complete list can exceed the reported page size of 30", async () => {
  const data = { result: "success", object: {
    aaData: Array.from({ length: 31 }, (_, index) => ({ zyid: `hw_${index}` })),
    iTotalDisplayRecords: "31", iDisplayStart: "0", iDisplayLength: "30",
  } };
  const response = Response.json(data);
  assert.equal(await checkedHomeworkFetch(async () => response)(origin + path), response);
  assert.deepEqual(await response.json(), data);
});

test("a missing filtered total fails even for an explicit empty list", async () => {
  for (const metadata of [{}, { iDisplayStart: "0" }, { iTotalRecords: "0" }]) {
    const fetch = checkedHomeworkFetch(async () => Response.json({
      result: "success", object: { aaData: [], ...metadata },
    }));
    await assert.rejects(fetch(origin + path), { reason: INCOMPLETE_HOMEWORK_LIST });
  }
});

test("invalid totals cannot be coerced into valid counts", async () => {
  for (const total of [null, true, false, [], {}, "", " ", "0.0", "1e0", "-1", "fake-private-value",
    -1, 0.5, "9007199254740992", Number.MAX_SAFE_INTEGER + 1]) {
    const fetch = checkedHomeworkFetch(async () => Response.json({
      result: "success", object: { aaData: [], iTotalDisplayRecords: total, iDisplayStart: "0" },
    }));
    await assert.rejects(fetch(origin + path), (error) => {
      assert.equal(error.reason, INCOMPLETE_HOMEWORK_LIST);
      assert.ok(!error.stack.includes("fake-private-value"));
      return true;
    });
  }
});

test("request paging fields do not determine whether a response list is complete", async () => {
  for (const rows of [[], [{ zyid: "hw_1" }]]) {
    for (const start of [undefined, null, "", "0", "30", "fake-private-value"]) {
      const data = { result: "success", object: {
        aaData: rows, iTotalDisplayRecords: String(rows.length), iDisplayStart: start,
      } };
      const response = Response.json(data);
      assert.equal(await checkedHomeworkFetch(async () => response)(origin + path), response);
      assert.deepEqual(await response.json(), JSON.parse(JSON.stringify(data)));
    }
  }
});

test("truncated pages and totals smaller than the returned rows fail", async () => {
  for (const [count, total] of [[30, "31"], [0, "1"], [1, "0"]]) {
    const response = Response.json({ result: "success", object: {
      aaData: Array.from({ length: count }, (_, index) => ({ zyid: `hw_${index}` })),
      iTotalDisplayRecords: total,
    } });
    await assert.rejects(checkedHomeworkFetch(async () => response)(origin + path), {
      reason: INCOMPLETE_HOMEWORK_LIST, check: "aaData.length",
    });
    assert.equal(response.bodyUsed, false);
  }
});

test("successful lists reject missing or malformed arrays without exposing private response data", async () => {
  for (const object of [undefined, null, {}, { aaData: null }, { aaData: {} }, { aaData: "fake-private-value" }]) {
    const response = Response.json({ result: "success",
      object: object && { ...object, iTotalDisplayRecords: "0", iDisplayStart: "0" },
      diagnostic: "fake-private-value",
    });
    const fetch = checkedHomeworkFetch(async () => response);
    await assert.rejects(fetch(new URL(origin + path + "?_csrf=fake-private-value")), (error) => {
      assert.equal(error.reason, INCOMPLETE_HOMEWORK_LIST);
      assert.equal(error.cause, undefined);
      assert.ok(!error.stack.includes("fake-private-value"));
      return true;
    });
  }
});

test("optional excellent lists, other endpoints, other origins and non-200 responses stay with the SDK", async () => {
  for (const [url, status] of [
    [origin + "/b/wlxt/kczy/zy/student/yxzylist", 200],
    [origin + "/b/kc/zhjw_v_code_xnxq/getCurrentAndNextSemester", 200],
    ["https://id.tsinghua.edu.cn" + path, 200],
    [origin + path, 403],
    [origin + path, 500],
  ]) {
    const response = Response.json({ result: "success" }, { status });
    response.clone = () => { throw new Error("must not inspect this response"); };
    assert.equal(await checkedHomeworkFetch(async () => response)(url), response);
    assert.equal(response.bodyUsed, false);
  }
});

test("login HTML and malformed JSON remain readable for SDK classification", async () => {
  for (const text of ["<html>login_timeout</html>", "invalid JSON fake-private-value"]) {
    const response = new Response(text);
    assert.equal(await checkedHomeworkFetch(async () => response)(new Request(origin + path)), response);
    assert.equal(await response.text(), text);
  }
});

test("server-declared business failures are left to the SDK", async () => {
  const data = { result: "failure", message: "fake-private-value" };
  const response = Response.json(data);
  assert.equal(await checkedHomeworkFetch(async () => response)(origin + path), response);
  assert.deepEqual(await response.json(), data);
});
