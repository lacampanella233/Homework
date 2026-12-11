// AI-assisted manual-session pipe entry; use the Python CLI for user operations.
import { pathToFileURL } from "node:url";
import { loadLearnClient } from "./session.mjs";
import { downloadHomeworkAttachments } from "./homework-attachments.mjs";

export async function main(args = process.argv.slice(2)) {
  if (args.length !== 4 || args.some((value) => !value.trim())) {
    console.error("Usage: node download-attachments.mjs <session-file> <course-id> <assignment-id> <temporary-dir>");
    return 2;
  }
  try {
    const [sessionFile, courseId, assignmentId, temporaryDir] = args;
    const helper = await loadLearnClient(sessionFile, { requestTimeout: 10_000 });
    const data = await downloadHomeworkAttachments(helper, courseId, assignmentId, temporaryDir);
    console.log(JSON.stringify(data));
    return 0;
  } catch {
    console.error("ERROR: Cannot download the selected homework's attachments; check the session and connection.");
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = await main();
}
