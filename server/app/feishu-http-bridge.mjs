#!/usr/bin/env node
// feishu-http-bridge.mjs — 把 feishu-enhanced MCP 的 2 个 tool 暴露成 HTTP（供跨机/云端 agent 用）
// 用法：node feishu-http-bridge.mjs [端口，默认 8765]
//   GET  /health                       → {"ok":true}
//   POST /call  body {"tool":"read_group_new","args":{...}} → 工具结果 JSON
//   POST /mcp   JSON-RPC（MCP 协议：initialize / tools/list / tools/call）→ 供远程 MCP 客户端直接连
// 依赖：同目录 feishu-enhanced-mcp.mjs；凭证走环境变量 FEISHU_APP_ID / FEISHU_APP_SECRET
import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const SERVER = join(HERE, "feishu-enhanced-mcp.mjs");
const PORT = Number(process.argv[2] || process.env.FEISHU_BRIDGE_PORT || 8765);
const TOOLS = new Set(["send_group_message", "read_group_new", "read_group_history", "download_group_file", "wiki_read", "wiki_append", "web_search"]);
const AUTH_TOKEN = process.env.FEISHU_BRIDGE_TOKEN || "";

function identEnv(req) {
  const id = req.headers["x-feishu-app-id"];
  const sec = req.headers["x-feishu-app-secret"];
  return (id && sec) ? { FEISHU_APP_ID: id, FEISHU_APP_SECRET: sec } : {};
}

function callMcp(tool, args, env) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [SERVER], { stdio: ["pipe", "pipe", "ignore"], env: { ...process.env, ...(env || {}) } });
    let buf = "";
    child.stdout.on("data", (d) => {
      buf += d.toString("utf8");
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, i).trim();
        buf = buf.slice(i + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch { continue; }
        if (msg.id === 1) {
          child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: tool, arguments: args || {} } }) + "\n");
        } else if (msg.id === 2) {
          resolve(msg);
          child.kill();
        }
      }
    });
    child.on("error", reject);
    child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "feishu-http-bridge", version: "1.0.0" } } }) + "\n");
  });
}

// 把任意 MCP 方法转发给 stdio 子进程（供 /mcp 远程 MCP 端点用）
function mcpRequest(method, params, env) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [SERVER], { stdio: ["pipe", "pipe", "ignore"], env: { ...process.env, ...(env || {}) } });
    let buf = "";
    child.stdout.on("data", (d) => {
      buf += d.toString("utf8");
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, i).trim();
        buf = buf.slice(i + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch { continue; }
        if (msg.id === 1) {
          if (method === "initialize") { resolve(msg.result); child.kill(); return; }
          child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 2, method, params: params || {} }) + "\n");
        } else if (msg.id === 2) {
          resolve(msg.error ? { __error: msg.error } : msg.result);
          child.kill();
        }
      }
    });
    child.on("error", reject);
    child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2024-11-05", capabilities: {}, clientInfo: { name: "feishu-http-bridge", version: "1.0.0" } } }) + "\n");
  });
}

const server = createServer(async (req, res) => {
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  if (AUTH_TOKEN && req.headers["x-auth-token"] !== AUTH_TOKEN) {
    res.statusCode = 401;
    res.end(JSON.stringify({ ok: false, error: "unauthorized" }));
    return;
  }
  if (req.method === "GET" && req.url === "/health") {
    res.end(JSON.stringify({ ok: true }));
    return;
  }
  if (req.method === "POST" && req.url.split("?")[0] === "/mcp") {
    const wantsSse = String(req.headers.accept || "").includes("text/event-stream");
    const reply = (obj, code) => {
      const s = JSON.stringify(obj);
      if (code) res.statusCode = code;
      if (wantsSse) {
        res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
        res.end("event: message\ndata: " + s + "\n\n");
      } else {
        res.end(s);
      }
    };
    let body = "";
    for await (const chunk of req) body += chunk;
    let rpc;
    try { rpc = JSON.parse(body || "{}"); } catch { reply({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } }, 400); return; }
    const id = rpc.id ?? null;
    if (!rpc.method) { reply({ jsonrpc: "2.0", id, error: { code: -32600, message: "invalid request" } }, 400); return; }
    if (String(rpc.method).startsWith("notifications/")) { res.statusCode = 202; res.end(); return; }
    try {
      let result;
      if (rpc.method === "initialize") {
        result = { protocolVersion: "2024-11-05", capabilities: { tools: {} }, serverInfo: { name: "feishu-enhanced", version: "1.0.0" } };
      } else if (rpc.method === "ping") {
        result = {};
      } else {
        result = await mcpRequest(rpc.method, rpc.params, identEnv(req));
        if (result && result.__error) { reply({ jsonrpc: "2.0", id, error: result.__error }); return; }
      }
      reply({ jsonrpc: "2.0", id, result });
    } catch (e) {
      reply({ jsonrpc: "2.0", id, error: { code: -32603, message: String(e?.message || e) } }, 500);
    }
    return;
  }
  if (req.method === "POST" && req.url === "/call") {
    let body = "";
    for await (const chunk of req) body += chunk;
    let reqObj;
    try { reqObj = JSON.parse(body || "{}"); } catch { res.statusCode = 400; res.end(JSON.stringify({ ok: false, error: "body 不是合法 JSON" })); return; }
    const tool = reqObj.tool;
    if (!TOOLS.has(tool)) { res.statusCode = 400; res.end(JSON.stringify({ ok: false, error: "未知 tool: " + tool })); return; }
    try {
      const msg = await callMcp(tool, reqObj.args, identEnv(req));
      if (msg.error || msg.result?.isError) {
        res.statusCode = 500;
        res.end(JSON.stringify({ ok: false, error: msg.error || msg.result?.content?.[0]?.text || "未知错误" }));
        return;
      }
      const text = msg.result?.content?.[0]?.text || "{}";
      res.end(JSON.stringify({ ok: true, result: JSON.parse(text) }));
    } catch (e) {
      res.statusCode = 500;
      res.end(JSON.stringify({ ok: false, error: String(e?.message || e) }));
    }
    return;
  }
  res.statusCode = 404;
  res.end(JSON.stringify({ ok: false, error: "not found" }));
});

server.listen(PORT, "0.0.0.0", () => {
  process.stdout.write(JSON.stringify({ ok: true, port: PORT }) + "\n");
});
