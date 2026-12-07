// AI-assisted offline example; no client dependency or network access.
// Match the real reader's path + course ID contract; never read the session.
if (process.argv.length !== 4) process.exit(2);
const courseId = process.argv[3];
console.error(`Reading mock homework for ${courseId}`);
process.stdout.write(JSON.stringify([
  {
    id: "student_record_1",
    baseId: "homework_1",
    title: "第一次作业：ε-δ",
    deadline: "2026-11-30T23:59:00+08:00",
  },
]));
