// AI-assisted read-only homework entry; Python integration is a separate learning task.
import { pathToFileURL } from "node:url";
import { FailReason } from "@robertying/thu-learn-lib";
import { loadLearnClient } from "./session.mjs";
import { INCOMPLETE_HOMEWORK_LIST } from "./homework-response.mjs";

export const HOMEWORK_REQUEST_TIMEOUT_MS = 10_000;

/** Read one course's homework list without fetching individual homework details. */
export async function readHomeworks(sessionFile, courseId, { requestTimeout = HOMEWORK_REQUEST_TIMEOUT_MS } = {}) {
  if (typeof courseId !== "string" || !courseId.trim()) {
    throw new TypeError("Course ID must be a non-empty string.");
  }
  try {
    const helper = await loadLearnClient(sessionFile, { requestTimeout });
    const homeworks = await helper.getHomeworkList(courseId, { details: "none" });
    // Keep the SDK names expected by Python's normalize_homeworks.
    return homeworks.map(({ baseId, title, deadline }) => ({ baseId, title, deadline }));
  } catch (error) {
    // SDK diagnostics can contain response bodies, tokens or request URLs.
    if (error?.reason === INCOMPLETE_HOMEWORK_LIST) {
      throw new Error("A required homework list is missing, invalid or incomplete; no result was returned.");
    }
    if (error?.reason === FailReason.NOT_LOGGED_IN) {
      throw new Error("Session expired; import a new session.");
    }
    if (error?.reason === FailReason.REQUEST_TIMEOUT) {
      throw new Error("Homework request timed out.");
    }
    throw new Error("Cannot read homeworks; check the session file and connection.");
  }
}

/** Write one JSON list or a short diagnostic, returning the process exit code. */
export async function main(args = process.argv.slice(2)) {
  if (args.length !== 2 || !args[0].trim() || !args[1].trim()) {
    console.error("Usage: node read-homeworks.mjs <session-file> <course-id>");
    return 2;
  }
  try {
    const result = await readHomeworks(args[0], args[1]);
    console.log(JSON.stringify(result));
    return 0;
  } catch (error) {
    console.error(`ERROR: ${error.message}`);
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = await main();
}
