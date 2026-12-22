#!/usr/bin/env node
// 飞书增强 MCP · T1007-PROTO Day1
// 只补 lark MCP 缺的两个高频 tool（不重复造轮子）：
//   1) read_group_new       读群新消息（带去重定位）
//   2) download_group_file  群附件/媒体下载
// 交付形态：本地 stdio MCP server，写进 config.toml 的 mcp_servers。
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createInterface } from "node:readline";

const W = process.env.FEISHU_WORK_DIR || "C:/Users/Administrator/Documents/Codex/2026-09-20/new-chat-3/work";
const CFG = process.env.FEISHU_CONFIG_TOML || "C:/Users/Administrator/.codex/config.toml";
const B = "https://open.feishu.cn/open-apis";
const DEFAULT_CHAT = "oc_b0a0734041ecfd948d499f09c71f5133";
const CURSOR = `${W}/mcp-群已读位置.json`; // 与巡群用的 群-已读位置.json 分开，互不干扰
const OUT_DIR = `${W}/群文件`;

let APP_ID = process.env.FEISHU_APP_ID || "";
let APP_SECRET = process.env.FEISHU_APP_SECRET || "";
if (!APP_ID || !APP_SECRET) {
  const cfg = readFileSync(CFG, "utf8");
  APP_ID = APP_ID || cfg.match(/["']-a["'],\s*["']([^"']+)["']/)?.[1] || "";
  APP_SECRET = APP_SECRET || cfg.match(/["']-s["'],\s*["']([^"']+)["']/)?.[1] || "";
}

let _token = null;
let _tokenAt = 0;
async function token() {
  if (_token && Date.now() - _tokenAt < 90 * 60 * 1000) return _token;
  const r = await fetch(`${B}/auth/v3/tenant_access_token/internal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ app_id: APP_ID, app_secret: APP_SECRET }),
  });
  const j = await r.json();
  if (!j.tenant_access_token) throw new Error("飞书 token 获取失败：" + JSON.stringify(j));
  _token = j.tenant_access_token;
  _tokenAt = Date.now();
  return _token;
}

function extractFields(m) {
  const out = {
    message_id: m.message_id,
    ts: Number(m.create_time ?? 0),
    type: m.msg_type,
    sender: m.sender?.id ?? "-",
  };
  let c = {};
  try {
    c = JSON.parse(m.body?.content ?? "{}");
  } catch {}
  if (m.msg_type === "text") {
    out.text = c.text ?? "";
  } else if (m.msg_type === "image") {
    out.image_key = c.image_key ?? "";
  } else if (m.msg_type === "file") {
    out.file_key = c.file_key ?? "";
    out.file_name = c.file_name ?? "";
  } else if (m.msg_type === "audio") {
    out.file_key = c.file_key ?? "";
    out.duration = c.duration ?? "";
  } else if (m.msg_type === "media") {
    out.file_key = c.file_key ?? "";
    out.file_name = c.file_name ?? "";
    out.image_key = c.image_key ?? "";
    out.duration = c.duration ?? "";
  } else if (m.msg_type === "post") {
    out.title = c.title ?? "";
    out.text = (c.content ?? [])
      .map((blk) => (Array.isArray(blk) ? blk.map((seg) => seg?.text ?? "").join("") : ""))
      .join("");
  } else if (m.msg_type === "sticker") {
    out.sticker_key = c.sticker_key ?? "";
  } else {
    out.raw = c;
  }
  return out;
}

async function readGroupNew(chatId, limit, cursorFile, sinceTs) {
  const pos = cursorFile || CURSOR;
  const override = sinceTs != null && sinceTs !== "" && !Number.isNaN(Number(sinceTs));
  let lastTs = override ? Number(sinceTs) : 0;
  if (!override) {
    try {
      lastTs = Number(JSON.parse(readFileSync(pos, "utf8")).lastTs ?? 0);
    } catch {}
  }
  const tk = await token();
  const q = new URLSearchParams({
    container_id_type: "chat",
    container_id: chatId,
    page_size: "50",
    sort_type: "ByCreateTimeDesc",
  });
  const r = await (await fetch(`${B}/im/v1/messages?${q}`, {
    headers: { Authorization: `Bearer ${tk}` },
  })).json();
  const all = (r.data?.items ?? []).map(extractFields).sort((a, b) => a.ts - b.ts);
  const newest = all.at(-1);
  const fresh = all.filter((m) => m.ts > lastTs).slice(-limit);
  const nextCursor = newest ? String(newest.ts) : String(lastTs);
  if (!override && newest && newest.ts > lastTs) {
    writeFileSync(pos, JSON.stringify({ lastTs: newest.ts, updated: new Date().toISOString() }));
  }
  return { messages: fresh, next_cursor: nextCursor, total_fresh: fresh.length, since_override: override || undefined };
}

// 读历史：按时间窗读群历史正文（补 read_group_new 只能增量读的短板）
// startTime/endTime：秒级时间戳；pageToken：翻页（传了则时间参数不生效，飞书规则）
async function readGroupHistory(chatId, { startTime, endTime, limit, pageToken, order } = {}) {
  const tk = await token();
  const cap = Math.min(Math.max(Number(limit) || 50, 1), 200);
  const out = [];
  let pageTok = pageToken || "";
  let hasMore = false;
  // 时间入参：秒级或毫秒级均可（>1e12 视为毫秒）；飞书 API 用秒
  const toSec = (v) => { const n = Number(v); return Number.isFinite(n) ? (n > 1e12 ? Math.floor(n / 1000) : Math.floor(n)) : null; };
  const st = toSec(startTime), et = toSec(endTime);
  do {
    const q = new URLSearchParams({
      container_id_type: "chat",
      container_id: chatId,
      page_size: "50",
      sort_type: order === "desc" ? "ByCreateTimeDesc" : "ByCreateTimeAsc",
    });
    if (st != null && et != null && !pageTok) {
      q.set("start_time", String(st));
      q.set("end_time", String(et));
    }
    if (pageTok) q.set("page_token", pageTok);
    const r = await (await fetch(`${B}/im/v1/messages?${q}`, { headers: { Authorization: `Bearer ${tk}` } })).json();
    if (r.code !== 0) throw new Error("读历史失败：" + r.msg);
    out.push(...(r.data?.items ?? []).map(extractFields));
    hasMore = !!r.data?.has_more;
    pageTok = r.data?.page_token || "";
  } while (hasMore && pageTok && out.length < cap);
  const messages = out.slice(0, cap);
  return { messages, total: messages.length, has_more: hasMore, next_page_token: pageTok || null };
}

function msgContent(m) {
  let body = {};
  try {
    body = JSON.parse(m.body?.content ?? "{}");
  } catch {}
  return body;
}

async function downloadGroupFile(chatId, { keyword, messageId, fileKey, outDir }) {
  const out = outDir || OUT_DIR;
  mkdirSync(out, { recursive: true });
  const tk = await token();
  const auth = { Authorization: `Bearer ${tk}` };
  const jobs = []; // { name, key, kind, message_id }

  if (messageId) {
    const r = await (await fetch(`${B}/im/v1/messages/${messageId}`, { headers: auth })).json();
    const m = r?.data?.items?.[0] ?? r?.data;
    if (!m) throw new Error("消息不存在或无权限：" + messageId);
    const body = msgContent(m);
    const t = m.msg_type;
    if (fileKey) {
      jobs.push({ name: body.file_name || fileKey, key: fileKey, kind: t === "image" ? "image" : "file", message_id: messageId });
    } else if (t === "image") {
      if (!body.image_key) throw new Error("该图片消息无 image_key");
      jobs.push({ name: `${messageId}.png`, key: body.image_key, kind: "image", message_id: messageId });
    } else if (["file", "media", "audio"].includes(t)) {
      if (!body.file_key) throw new Error("该消息无 file_key");
      jobs.push({ name: body.file_name || `${messageId}`, key: body.file_key, kind: "file", message_id: messageId });
    } else {
      throw new Error("该消息类型没有可下载附件：" + t);
    }
  } else if (fileKey) {
    // 只有 file_key：反查最近消息里带这个 key 的那条（下载接口必须带 message_id）
    let found = null;
    let pageToken = "";
    for (let page = 0; page < 16 && !found; page += 1) {
      const q = new URLSearchParams({ container_id_type: "chat", container_id: chatId, page_size: "50", sort_type: "ByCreateTimeDesc" });
      if (pageToken) q.set("page_token", pageToken);
      const r = await (await fetch(`${B}/im/v1/messages?${q}`, { headers: auth })).json();
      for (const mm of r?.data?.items ?? []) {
        const b = msgContent(mm);
        if (b.file_key === fileKey || b.image_key === fileKey) {
          found = { m: mm, body: b };
          break;
        }
      }
      if (!r?.data?.has_more) break;
      pageToken = r.data.page_token;
    }
    if (!found) throw new Error("最近消息里没找到这个 file_key：" + fileKey);
    jobs.push({ name: found.body.file_name || fileKey, key: fileKey, kind: found.m.msg_type === "image" ? "image" : "file", message_id: found.m.message_id });
  } else {
    let pageToken = "";
    for (let page = 0; page < 16; page += 1) {
      const q = new URLSearchParams({ container_id_type: "chat", container_id: chatId, page_size: "50", sort_type: "ByCreateTimeDesc" });
      if (pageToken) q.set("page_token", pageToken);
      const r = await (await fetch(`${B}/im/v1/messages?${q}`, { headers: auth })).json();
      for (const m of r?.data?.items ?? []) {
        if (!["file", "media"].includes(m.msg_type)) continue;
        const body = msgContent(m);
        const name = body.file_name || body.file_key || m.msg_type;
        if (keyword && !name.includes(keyword)) continue;
        jobs.push({ name, key: body.file_key, kind: "file", message_id: m.message_id });
      }
      if (!r?.data?.has_more) break;
      pageToken = r.data.page_token;
    }
  }

  const saved = [];
  for (const j of jobs) {
    const res = await fetch(
      `${B}/im/v1/messages/${j.message_id}/resources/${j.key}?type=${j.kind}`,
      { headers: auth },
    );
    if (!res.ok) {
      saved.push({ name: j.name, ok: false, error: `HTTP ${res.status}` });
      continue;
    }
    const buf = Buffer.from(await res.arrayBuffer());
    writeFileSync(`${out}/${j.name}`, buf);
    saved.push({ name: j.name, ok: true, local_path: `${out}/${j.name}`, bytes: buf.length });
  }
  return { matched: jobs.length, saved };
}

const TOOLS = [
  {
    name: "send_group_message",
    description: "往飞书群发一条纯文本消息（默认发 AI协作群）。",
    inputSchema: {
      type: "object",
      properties: {
        text: { type: "string", description: "要发送的纯文本内容" },
        chat_id: { type: "string", description: "群ID，缺省用 AI协作群" },
      },
      required: ["text"],
    },
  },
  {
    name: "read_group_new",
    description: "读飞书群上次读取之后的新消息（带去重定位），返回消息列表和下一个游标。",
    inputSchema: {
      type: "object",
      properties: {
        chat_id: { type: "string", description: "群ID，缺省用 AI协作群" },
        limit: { type: "integer", description: "最多返回条数，默认8，最大50" },
        cursor_file: { type: "string", description: "自定义游标文件路径，缺省用内置去重位置" },
        since_ts: { type: "integer", description: "可选：指定起点(秒级时间戳)，忽略游标文件且不回写游标；用于重读某时间点之后的消息" },
      },
    },
  },
  {
    name: "read_group_history",
    description: "读飞书群历史消息正文（按时间窗），补足 read_group_new 只能增量读的短板，让新沙箱/情报官能自己读群历史。",
    inputSchema: {
      type: "object",
      properties: {
        chat_id: { type: "string", description: "群ID，缺省用 AI协作群" },
        start_time: { type: "integer", description: "起始时间，秒/毫秒时间戳均可（>1e12 视为毫秒）；与 end_time 同时给" },
        end_time: { type: "integer", description: "结束时间，秒/毫秒时间戳均可（>1e12 视为毫秒）；与 start_time 同时给" },
        limit: { type: "integer", description: "最多返回条数，默认50，最大200" },
        page_token: { type: "string", description: "翻页标记，首次不填（传了则时间参数不生效）" },
        order: { type: "string", description: "asc(默认，由早到晚) / desc(由晚到早)" },
      },
    },
  },
  {
    name: "wiki_read",
    description: "读飞书知识库某节点的正文（docx）。给 node_token 即可。",
    inputSchema: {
      type: "object",
      properties: {
        node_token: { type: "string", description: "知识库节点 token" },
      },
      required: ["node_token"],
    },
  },
  {
    name: "wiki_append",
    description: "往飞书知识库已有文档末尾追加内容（支持 #/##/### 标题、- 列表、普通段落）。",
    inputSchema: {
      type: "object",
      properties: {
        node_token: { type: "string", description: "知识库节点 token" },
        text: { type: "string", description: "要追加的 Markdown 文本" },
      },
      required: ["node_token", "text"],
    },
  },
  {
    name: "web_search",
    description: "联网搜索（anysearch）。返回结果列表，供媒体层/情报层抓资料用。",
    inputSchema: {
      type: "object",
      properties: {
        query: { type: "string", description: "搜索词" },
        max_results: { type: "integer", description: "返回条数，1-10，默认 5" },
        domain: { type: "string", description: "可选垂类：general/social_media/finance/academic 等" },
      },
      required: ["query"],
    },
  },
  {
    name: "download_group_file",
    description: "下载飞书群附件/媒体。三种入参：message_id（下该消息附件）、file_key（反查后下）、keyword（按文件名搜群下）。",
    inputSchema: {
      type: "object",
      properties: {
        message_id: { type: "string", description: "指定消息ID，下载该消息里的附件（图片/文件/媒体）" },
        file_key: { type: "string", description: "指定 file_key（图片用 image_key），无 message_id 时会反查最近消息" },
        keyword: { type: "string", description: "文件名关键词，空=全部" },
        out_dir: { type: "string", description: "下载目录，缺省 work/群文件" },
        chat_id: { type: "string", description: "群ID，缺省用 AI协作群" },
      },
    },
  },
];

async function callTool(name, args) {
  const chatId = args?.chat_id || DEFAULT_CHAT;
  if (name === "web_search") {
    const q = String(args?.query ?? "").trim();
    if (!q) throw new Error("需要 query");
    const body = { query: q, max_results: Math.min(Math.max(Number(args?.max_results) || 5, 1), 10) };
    if (args?.domain) body.domain = String(args.domain);
    const headers = { "Content-Type": "application/json", "X-Anysearch-Client": "skill/3.1.1" };
    if (process.env.ANYSEARCH_API_KEY) headers.Authorization = "Bearer " + process.env.ANYSEARCH_API_KEY;
    const r = await (await fetch("https://api.anysearch.com/v1/search", {
      method: "POST", headers, body: JSON.stringify(body),
    })).json();
    return r;
  }
  if (name === "wiki_append") {
    const nodeTok = args?.node_token;
    const text = String(args?.text ?? "");
    if (!nodeTok || !text) throw new Error("需要 node_token 和 text");
    const tk = await token();
    const auth = { Authorization: `Bearer ${tk}`, "Content-Type": "application/json" };
    const info = await (await fetch(`${B}/wiki/v2/spaces/get_node?token=${nodeTok}&obj_type=wiki`, { headers: auth })).json();
    const docId = info.data?.node?.obj_token;
    if (!docId) throw new Error("拿不到文档 token：" + (info.msg || ""));
    const h2 = (c) => ({ block_type: 4, heading2: { elements: [{ text_run: { content: c } }], style: {} } });
    const h3 = (c) => ({ block_type: 5, heading3: { elements: [{ text_run: { content: c } }], style: {} } });
    const par = (c) => ({ block_type: 2, text: { elements: [{ text_run: { content: c } }], style: {} } });
    const li = (c) => ({ block_type: 12, bullet: { elements: [{ text_run: { content: c } }], style: {} } });
    const blocks = [];
    for (const raw of text.split(/\r?\n/)) {
      const line = raw.trimEnd();
      if (!line.trim()) continue;
      if (line.startsWith("### ")) blocks.push(h3(line.slice(4).trim()));
      else if (line.startsWith("## ")) blocks.push(h2(line.slice(3).trim()));
      else if (line.startsWith("# ")) blocks.push(h2(line.slice(2).trim()));
      else if (line.startsWith("- ")) blocks.push(li(line.slice(2).trim()));
      else blocks.push(par(line.trim()));
    }
    let added = 0;
    for (let i = 0; i < blocks.length; i += 40) {
      const chunk = blocks.slice(i, i + 40);
      const r = await (await fetch(`${B}/docx/v1/documents/${docId}/blocks/${docId}/children?document_revision_id=-1`, {
        method: "POST", headers: auth, body: JSON.stringify({ children: chunk, index: -1 }),
      })).json();
      if (r.code !== 0) throw new Error("追加失败：" + r.msg);
      added += chunk.length;
    }
    return { node_token: nodeTok, doc_id: docId, blocks_added: added, status: "ok" };
  }
  if (name === "wiki_read") {
    const nodeTok = args?.node_token;
    if (!nodeTok) throw new Error("需要 node_token");
    const tk = await token();
    const auth = { Authorization: `Bearer ${tk}` };
    const node = await (await fetch(`${B}/wiki/v2/spaces/get_node?token=${nodeTok}`, { headers: auth })).json();
    if (node.code !== 0) throw new Error("取节点失败：" + node.msg);
    const n = node.data?.node ?? {};
    let content = "";
    if (n.obj_type === "docx") {
      const d = await (await fetch(`${B}/docx/v1/documents/${n.obj_token}/raw_content`, { headers: auth })).json();
      if (d.code !== 0) throw new Error("读正文失败：" + d.msg);
      content = d.data?.content ?? "";
    }
    return { node_token: n.node_token, title: n.title, obj_type: n.obj_type, content };
  }
  if (name === "send_group_message") {
    const text = String(args?.text ?? "");
    if (!text) throw new Error("text 不能为空");
    const tk = await token();
    const r = await (await fetch(`${B}/im/v1/messages?receive_id_type=chat_id`, {
      method: "POST",
      headers: { Authorization: `Bearer ${tk}`, "Content-Type": "application/json" },
      body: JSON.stringify({ receive_id: chatId, msg_type: "text", content: JSON.stringify({ text }) }),
    })).json();
    if (r.code !== 0) throw new Error("发送失败：" + r.msg);
    return { message_id: r.data?.message_id, status: "ok" };
  }
  if (name === "read_group_new") {
    const limit = Math.min(Math.max(Number(args?.limit ?? 8) || 8, 1), 50);
    return await readGroupNew(chatId, limit, args?.cursor_file || null, args?.since_ts ?? null);
  }
  if (name === "read_group_history") {
    return await readGroupHistory(chatId, {
      startTime: args?.start_time ?? null,
      endTime: args?.end_time ?? null,
      limit: args?.limit ?? 50,
      pageToken: args?.page_token ?? "",
      order: args?.order ?? "asc",
    });
  }
  if (name === "download_group_file") {
    return await downloadGroupFile(chatId, {
      keyword: args?.keyword ?? "",
      messageId: args?.message_id ?? null,
      fileKey: args?.file_key ?? null,
      outDir: args?.out_dir || null,
    });
  }
  throw new Error("unknown tool: " + name);
}

function send(obj) {
  process.stdout.write(JSON.stringify(obj) + "\n");
}

const rl = createInterface({ input: process.stdin, terminal: false });
async function handle(msg) {
  if (msg.method === "initialize") {
    send({
      jsonrpc: "2.0",
      id: msg.id,
      result: {
        protocolVersion: "2024-11-05",
        capabilities: { tools: {} },
        serverInfo: { name: "feishu-enhanced-mcp", version: "1.0.0" },
      },
    });
    return;
  }
  if (msg.method === "tools/list") {
    send({ jsonrpc: "2.0", id: msg.id, result: { tools: TOOLS } });
    return;
  }
  if (msg.method === "tools/call") {
    try {
      const out = await callTool(msg.params?.name, msg.params?.arguments ?? {});
      send({
        jsonrpc: "2.0",
        id: msg.id,
        result: { content: [{ type: "text", text: JSON.stringify(out, null, 2) }], isError: false },
      });
    } catch (e) {
      send({
        jsonrpc: "2.0",
        id: msg.id,
        result: { content: [{ type: "text", text: String(e?.message || e) }], isError: true },
      });
    }
    return;
  }
  if (msg.method === "ping") {
    send({ jsonrpc: "2.0", id: msg.id, result: {} });
  }
  // 其余（notifications/unknown）忽略
}

let queue = Promise.resolve();
rl.on("line", (line) => {
  line = line.trim();
  if (!line) return;
  let msg;
  try {
    msg = JSON.parse(line);
  } catch {
    return;
  }
  queue = queue.then(() => handle(msg)).catch(() => {});
});
