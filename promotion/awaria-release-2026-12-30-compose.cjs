const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFile, writeFile } = require("node:fs/promises");
const { createRequire } = require("node:module");
const path = require("node:path");
const workspace = process.env.VNREVIVAL_SOURCE || "/Users/antonkrutov/Desktop/SiteForMods";
const sharp = createRequire(path.join(workspace, "package.json"))("sharp");

const stem = "awaria-release-2026-12-30";
const sha = (bytes) => createHash("sha256").update(bytes).digest("hex");

async function main() {
  const original = await readFile(path.join(__dirname, stem + "-official-steam-screenshot.jpg"));
  const sourceSha256 = sha(original);
  assert.equal(sourceSha256, "7bc79d1913d4db166c0fc0e5bcbc8a84380db1b27f579fea33f7e36230c4427d");
  const source = await sharp(original).metadata();
  assert.equal(source.width, 1920);
  assert.equal(source.height, 1080);
  const bounds = { left: 52, top: 376, width: 976, height: 549 };
  const frame = await sharp(original).resize(bounds.width, bounds.height, { fit: "inside", kernel: "lanczos3" }).png().toBuffer();
  const layout = `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">
  <defs>
    <linearGradient id="background" x2="0.8" y2="1">
      <stop offset="0" stop-color="#21172e"/>
      <stop offset="0.58" stop-color="#100d19"/>
      <stop offset="1" stop-color="#1a1226"/>
    </linearGradient>
    <pattern id="grid" width="54" height="54" patternUnits="userSpaceOnUse">
      <path d="M0 54V0H54" fill="none" stroke="#9e78b7" stroke-opacity="0.075" stroke-width="1"/>
    </pattern>
  </defs>
  <rect width="1080" height="1350" fill="url(#background)"/>
  <rect width="1080" height="1350" fill="url(#grid)"/>
  <rect width="1080" height="8" fill="#9ded49"/>
  <path d="M49 115H1031 M49 978H1031 M49 1211H1031" fill="none" stroke="#694e7c" stroke-width="2"/>
  <path d="M920 147H1018V290H988V325H938 M977 147V250H948V293H907" fill="none" stroke="#624775" stroke-width="2"/>
  <path d="M1018 282V290H1010 M941 293H907" fill="none" stroke="#a6e868" stroke-width="2"/>
  <path d="M948 1140H1017V1088H1004 M1017 1088H1029" fill="none" stroke="#6c507f" stroke-width="2"/>
  <rect x="48" y="372" width="984" height="557" fill="#584464"/>
  <rect x="50" y="374" width="980" height="553" fill="#100b13"/>
  <path d="M48 414V372H90 M990 929H1032V887" fill="none" stroke="#b4ed79" stroke-width="4"/>
  <g font-family="Arial, Helvetica, sans-serif">
    <text x="50" y="80" fill="#b3ed77" font-size="27" letter-spacing="5" font-weight="700">VN REVIVAL</text>
    <text x="1030" y="80" fill="#d1c2d9" text-anchor="end" font-size="24" font-weight="700" letter-spacing="2">VERSION 1.0.1</text>
    <text x="46" y="269" fill="#f6eefa" font-family="Impact, Arial Black, Arial, sans-serif" font-size="161" font-weight="900" letter-spacing="1">AWARIA</text>
    <rect x="53" y="302" width="30" height="5" fill="#acee59"/>
    <text x="99" y="315" fill="#cbbcd6" font-size="25" letter-spacing="4" font-weight="700">WINDOWS LOCALIZATION</text>
    <text x="49" y="1079" fill="#b2f373" font-family="Arial Black, Arial, sans-serif" font-size="65" font-weight="900" letter-spacing="-1">29 LANGUAGES</text>
    <text x="54" y="1145" fill="#e2d4e7" font-size="31" font-weight="700" letter-spacing="2">STEAM / ITCH.IO</text>
    <text x="54" y="1285" fill="#f4e9f6" font-size="31" font-weight="700">vnrevival.fun</text>
  </g>
</svg>`;
  const poster = await sharp(Buffer.from(layout)).composite([{ input: frame, left: bounds.left, top: bounds.top }]).png().toBuffer();
  const storedFrame = await sharp(poster).extract(bounds).removeAlpha().raw().toBuffer();
  const unchangedFrame = await sharp(frame).removeAlpha().raw().toBuffer();
  assert.ok(storedFrame.equals(unchangedFrame));
  const output = await sharp(poster).metadata();
  assert.equal(output.width, 1080);
  assert.equal(output.height, 1350);
  assert.ok(poster.length < 10_000_000);
  const telegram = (await readFile(path.join(__dirname, stem + "-telegram.txt"), "utf8")).trimEnd();
  const discord = (await readFile(path.join(__dirname, stem + "-discord.txt"), "utf8")).trimEnd();
  assert.ok(telegram.length <= 1024);
  assert.ok(discord.length <= 2000);
  assert.ok(discord.startsWith("@everyone\n") && discord.match(/@everyone/g).length === 1);
  assert.ok(discord.includes("https://vnrevival.fun/share/awaria") && telegram.includes("https://vnrevival.fun/share/awaria"));
  await writeFile(path.join(__dirname, stem + ".png"), poster, {flag:"wx"});
  console.log(JSON.stringify({sourceSha256, posterSha256:sha(poster), bytes:poster.length, width:output.width,
    height:output.height, frame:bounds, telegramCharacters:telegram.length, discordCharacters:discord.length}));
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
