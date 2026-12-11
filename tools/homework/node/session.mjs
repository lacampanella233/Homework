// AI-assisted browser session loading and conversion; no network access.
import { readFile } from "node:fs/promises";
import { Learn2018Helper } from "@robertying/thu-learn-lib";
import { CookieJar, cookieJarConfig } from "@robertying/thu-learn-lib/cookies";
import { checkedHomeworkFetch } from "./homework-response.mjs";

const LEARN_ORIGIN = "https://learn.tsinghua.edu.cn";
const COOKIE_NAME = /^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/;
const CONTROL_CHARACTERS = /[\u0000-\u001f\u007f]/;

/** Build a client from Cookie and CSRF values without sending requests. */
export function createLearnClient(session, { requestTimeout } = {}) {
  if (session === null || typeof session !== "object" || Array.isArray(session)) {
    throw new TypeError("Session must be an object.");
  }
  const { cookie_header, csrf_token } = session;
  if (
    typeof cookie_header !== "string" || !cookie_header.trim() ||
    typeof csrf_token !== "string" || !csrf_token.trim()
  ) {
    throw new TypeError("Session requires non-empty cookie_header and csrf_token strings.");
  }
  const header = cookie_header.trim();
  const token = csrf_token.trim();
  if (CONTROL_CHARACTERS.test(header) || CONTROL_CHARACTERS.test(token)) {
    throw new TypeError("Session values must not contain control characters.");
  }

  const jar = new CookieJar();
  const names = new Set();
  try {
    for (const part of header.split(";")) {
      const separator = part.indexOf("=");
      const name = part.slice(0, separator).trim();
      if (separator <= 0 || !COOKIE_NAME.test(name) || names.has(name)) {
        throw new TypeError("Invalid Cookie header.");
      }
      names.add(name);
      // No Domain attribute: imported cookies belong only to this HTTPS host.
      jar.setCookieSync(`${part.trim()}; Path=/; Secure; HttpOnly`, LEARN_ORIGIN);
    }
  } catch {
    // Cookie-library errors can include input values; do not attach the cause.
    throw new TypeError("Cookie header must contain valid, uniquely named cookies.");
  }

  const config = cookieJarConfig(jar);
  const helper = new Learn2018Helper({
    ...config, fetch: checkedHomeworkFetch(config.fetch), requestTimeout,
    cookieHeader: (url) => jar.getCookieString(url),
  });
  helper.setCSRFToken(token);
  return helper;
}

/** Load a client from a UTF-8 session file without sending requests. */
export async function loadLearnClient(sessionFile, options) {
  let text;
  try {
    text = await readFile(sessionFile, "utf8");
  } catch {
    throw new Error("Cannot read session file.");
  }

  let session;
  try {
    session = JSON.parse(text);
  } catch {
    // JSON parser diagnostics may contain a fragment of the session values.
    throw new SyntaxError("Session file must contain valid JSON.");
  }
  return createLearnClient(session, options);
}
