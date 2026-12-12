// Repo checks. Run with `npm run check`; CI runs it on every push.
//
// - Every SKILL.md frontmatter parses with `yaml` (the parser the skills.sh installer uses)
//   and follows the Agent Skills spec: name matches its folder, name format, length limits.
// - Every skill is listed in .claude-plugin/plugin.json, linked from README.md and its
//   category README, and has agents/openai.yaml and a docs page at docs/<category>/<name>.md.
// - No em dashes in Markdown prose.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { parseDocument } from "yaml";

const root = fileURLToPath(new URL("..", import.meta.url));
const failures = [];
const fail = (where, msg) => failures.push(`${where}: ${msg}`);
const read = (p) => readFileSync(join(root, p), "utf8");
const posix = (p) => p.split(sep).join("/");

function* walk(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === "node_modules" || entry.name.startsWith(".git")) continue;
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(path);
    else yield path;
  }
}

const files = [...walk(root)].map((p) => posix(relative(root, p)));
const skillFiles = files.filter((f) => f.startsWith("skills/") && f.endsWith("/SKILL.md"));
const NAME = /^[a-z0-9]+(-[a-z0-9]+)*$/;

const plugin = JSON.parse(read(".claude-plugin/plugin.json"));
const pluginSkills = new Set(plugin.skills.map((s) => s.replace(/^\.\//, "")));
const readme = read("README.md");

for (const file of skillFiles) {
  const dir = file.slice(0, -"/SKILL.md".length);
  const [, category, folder, ...rest] = dir.split("/");
  if (rest.length) fail(file, "skills must sit at skills/<category>/<name>/SKILL.md");

  const match = read(file).match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!match) {
    fail(file, "no frontmatter block");
    continue;
  }
  const doc = parseDocument(match[1], { strict: true, uniqueKeys: true });
  if (doc.errors.length) {
    fail(file, doc.errors[0].message.split("\n")[0]);
    continue;
  }
  const data = doc.toJS() ?? {};
  for (const key of ["name", "description"]) {
    if (typeof data[key] !== "string" || !data[key].trim()) fail(file, `missing \`${key}\``);
  }
  if (typeof data.name === "string") {
    if (data.name !== folder) fail(file, `name "${data.name}" does not match folder "${folder}"`);
    if (!NAME.test(data.name) || data.name.length > 64) fail(file, `name "${data.name}" breaks the Agent Skills name rules`);
  }
  if (typeof data.description === "string" && data.description.length > 1024)
    fail(file, `description is ${data.description.length} chars (max 1024)`);
  if (data.compatibility !== undefined && String(data.compatibility).length > 500)
    fail(file, "compatibility is over 500 chars");

  if (!pluginSkills.has(dir)) fail(file, "not listed in .claude-plugin/plugin.json `skills`");
  if (!readme.includes(`(./${dir}/SKILL.md)`)) fail(file, "not linked from README.md");
  const categoryReadme = `skills/${category}/README.md`;
  if (!files.includes(categoryReadme)) fail(file, `missing ${categoryReadme}`);
  else if (!read(categoryReadme).includes(`(./${folder}/SKILL.md)`)) fail(file, `not linked from ${categoryReadme}`);
  if (!files.includes(`${dir}/agents/openai.yaml`)) fail(file, "missing agents/openai.yaml");
  if (!files.includes(`docs/${category}/${folder}.md`)) fail(file, `missing docs/${category}/${folder}.md`);
}

for (const path of pluginSkills) {
  if (!existsSync(join(root, path, "SKILL.md"))) fail(".claude-plugin/plugin.json", `${path} has no SKILL.md`);
}

for (const file of files.filter((f) => f.endsWith(".md"))) {
  read(file).split("\n").forEach((line, i) => {
    if (line.includes("\u2014")) fail(`${file}:${i + 1}`, "em dash; rewrite with a comma, colon, period or parentheses");
  });
}

if (failures.length) {
  console.error(failures.join("\n"));
  console.error(`\n${failures.length} problem(s).`);
  process.exit(1);
}
console.log(`OK: ${skillFiles.length} skills checked.`);
