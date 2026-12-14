#!/usr/bin/env node
/*
 * Batch export the authenticated user's Mahjong Soul match-opening hands.
 * Uses the open-source amae-koromo-scripts WebSocket client (Apache-2.0),
 * pinned by the workflow to a reviewed upstream commit.
 * Credentials are read only from environment variables and never written to disk.
 */
const fs = require("fs");
const path = require("path");
const protobuf = require("protobufjs");
const { createMajsoulConnection, fetchLatestDataDefinition } = require(process.env.MAJSOUL_LIB);

const ACCOUNT_ID = String(process.env.ACCOUNT_ID || "8475991");
const DAYS_BACK = Math.max(1, Math.min(90, Number(process.env.DAYS_BACK || 14)));
const PAGE_SIZE = 30;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function value(obj, ...keys) {
  for (const key of keys) if (obj && obj[key] !== undefined && obj[key] !== null) return obj[key];
  return undefined;
}
function shanghaiTime(seconds) {
  const d = new Date(Number(seconds) * 1000);
  const local = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false
  }).format(d);
  return local.replace(" ", "T") + "+08:00";
}
function decodeWrapped(root, bytes) {
  const wrapperType = root.nested.lq.Wrapper;
  const wrapper = wrapperType.decode(bytes);
  const payloadType = root.lookupType(wrapper.name);
  return { name: wrapper.name, payload: payloadType.decode(wrapper.data) };
}
async function getRecordBytes(response) {
  if (response.data && response.data.length) return Buffer.from(response.data);
  if (response.data_url) {
    const downloaded = await fetch(response.data_url);
    if (!downloaded.ok) throw new Error("Replay data download failed: HTTP " + downloaded.status);
    return Buffer.from(await downloaded.arrayBuffer());
  }
  throw new Error("Replay response has neither data nor data_url.");
}
function firstRound(root, gameBytes) {
  const outer = decodeWrapped(root, gameBytes);
  if (!outer.name.endsWith("GameDetailRecords")) throw new Error("Unexpected replay envelope: " + outer.name);
  const payload = outer.payload;
  let entries = [];
  if (Number(payload.version || 0) >= 210715) {
    entries = (payload.actions || []).map((x) => x.result).filter((x) => x && x.length);
  } else {
    entries = payload.records || [];
  }
  for (const entry of entries) {
    const item = decodeWrapped(root, entry);
    if (item.name.endsWith("RecordNewRound")) return item.payload;
  }
  throw new Error("No RecordNewRound found in replay.");
}
async function ensureClientDefinition() {
  const base = "https://game.maj-soul.com/1/";
  const versionResponse = await fetch(base + "version.json");
  if (!versionResponse.ok) throw new Error("Could not read Mahjong Soul client version.");
  const versionInfo = await versionResponse.json();
  const resourceResponse = await fetch(base + "resversion" + versionInfo.version + ".json");
  if (!resourceResponse.ok) throw new Error("Could not read Mahjong Soul resource manifest.");
  const resources = await resourceResponse.json();
  const prefix = resources.res["res/proto/liqi.json"].prefix;
  const definitionResponse = await fetch(base + prefix + "/res/proto/liqi.json");
  if (!definitionResponse.ok) throw new Error("Could not download Mahjong Soul protocol definition.");
  const definition = await definitionResponse.json();
  const target = path.join(path.dirname(process.env.MAJSOUL_LIB), "liqi.json");
  fs.writeFileSync(target, JSON.stringify(definition), "utf8");
}

async function main() {
  const accessToken = process.env.MAJSOUL_ACCESS_TOKEN;
  if (!accessToken) throw new Error("MAJSOUL_ACCESS_TOKEN secret is not configured.");
  await ensureClientDefinition();
  const conn = await createMajsoulConnection(accessToken);
  try {
    const { dataDefinition } = await fetchLatestDataDefinition();
    const root = protobuf.Root.fromJSON(dataDefinition);
    const cutoff = Math.floor(Date.now() / 1000) - DAYS_BACK * 86400;
    const records = [];
    let start = 1;
    let reachedCutoff = false;

    for (let page = 0; page < 20 && !reachedCutoff; page++) {
      const response = await conn.rpcCall(".lq.Lobby.fetchGameRecordList", {
        start, count: PAGE_SIZE
      });
      const list = response.record_list || [];
      if (!list.length) break;
      records.push(...list);
      const oldest = Math.min(...list.map((r) => Number(value(r, "start_time", "startTime") || 0)));
      if (oldest && oldest < cutoff) reachedCutoff = true;
      if (list.length < PAGE_SIZE) break;
      start += list.length;
    }

    const recent = records.filter((r) => Number(value(r, "start_time", "startTime") || 0) >= cutoff);
    const games = [];
    let checked = 0;
    for (const record of recent) {
      const uuid = value(record, "uuid");
      if (!uuid) continue;
      const detail = await conn.rpcCall(".lq.Lobby.fetchGameRecord", {
        game_uuid: uuid,
        client_version_string: conn.clientVersionString
      });
      const head = detail.head || record;
      const accounts = value(head, "accounts") || [];
      if (accounts.length !== 4) continue;
      if (!accounts.some((a) => String(value(a, "account_id", "accountId")) === ACCOUNT_ID)) {
        continue;
      }
      const bytes = await getRecordBytes(detail);
      const round = firstRound(root, bytes);
      const players = accounts.map((a) => {
        const accountId = value(a, "account_id", "accountId");
        const seat = Number(value(a, "seat"));
        const hand = round["tiles" + seat];
        return {
          account_id: Number(accountId),
          seat,
          starting_hand: Array.isArray(hand) ? hand : []
        };
      }).filter((p) => p.starting_hand.length === 13 || p.starting_hand.length === 14);
      const startTime = Number(value(head, "start_time", "startTime") || value(record, "start_time", "startTime") || 0);
      games.push({
        uuid,
        start_time: shanghaiTime(startTime),
        mode_id: value(head, "mode_id", "modeId") || value(record, "mode_id", "modeId") || null,
        players
      });
      checked++;
      if (checked % 10 === 0) console.log("Fetched " + checked + " replay details.");
      await sleep(1000); // conservative per-account request pacing
    }

    if (!games.length) throw new Error("No matching replays found in the selected date range.");
    const output = path.join("mahjong-analyzer", "input", "replays.json");
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.writeFileSync(output, JSON.stringify({ games }, null, 2), "utf8");
    console.log("Exported " + games.length + " matches for account " + ACCOUNT_ID + " to " + output);
  } finally {
    if (typeof conn.close === "function") conn.close();
  }
}
main().catch((error) => {
  // Never print the token, even if an upstream error accidentally includes it.
  const token = process.env.MAJSOUL_ACCESS_TOKEN || "";
  let message = error && error.stack ? error.stack : String(error);
  if (token) message = message.split(token).join("[REDACTED]");
  console.error(message);
  process.exit(1);
});
