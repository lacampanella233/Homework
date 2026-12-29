// AI-assisted manual-session entry. Never forward SDK diagnostics or URLs.
import { loadLearnClient } from "./session.mjs";
import { downloadCourseFile, readCourseFiles } from "./course-files.mjs";

const args = process.argv.slice(2);
if (![2, 5].includes(args.length) || !args.every(value => value.trim())) {
  process.exitCode = 2;
} else {
  try {
    const helper = await loadLearnClient(args[0], { requestTimeout: 10_000 });
    const data = args.length === 2
      ? await readCourseFiles(helper, args[1])
      : await downloadCourseFile(helper, ...args.slice(1));
    console.log(JSON.stringify(data));
  } catch {
    console.error("Cannot read course files; check the session and connection.");
    process.exitCode = 1;
  }
}
