import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { WebStandardStreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js";
import { tools } from "./review.js";

const annotations = {
  readOnlyHint: true,
  destructiveHint: false,
  openWorldHint: false,
  idempotentHint: true,
};
const securitySchemes = [{ type: "noauth" }];

export function createServer() {
  const server = new McpServer({
    name: "app-review-companion",
    version: "1.0.0",
  });
  for (const [name, { run, ...config }] of Object.entries(tools)) {
    server.registerTool(
      name,
      { ...config, annotations, _meta: { securitySchemes } },
      async (input) => {
        const result = run(input);
        return {
          structuredContent: result,
          content: [{ type: "text", text: JSON.stringify(result) }],
        };
      },
    );
  }
  return server;
}

const allowedOrigins = new Set([
  "https://chatgpt.com",
  "https://platform.openai.com",
]);
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (
      url.pathname === "/.well-known/openai-apps-challenge" &&
      env.OPENAI_CHALLENGE &&
      request.method === "GET"
    ) {
      return new Response(env.OPENAI_CHALLENGE, {
        headers: { "Cache-Control": "no-store", "Content-Type": "text/plain" },
      });
    }
    if (url.pathname !== "/mcp")
      return new Response("Not found", { status: 404 });
    const origin = request.headers.get("Origin");
    if (origin && origin !== url.origin && !allowedOrigins.has(origin))
      return new Response(null, { status: 403 });
    const headers = {
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      Vary: "Origin",
    };
    if (origin) headers["Access-Control-Allow-Origin"] = origin;
    if (request.method === "OPTIONS")
      return new Response(null, {
        status: 204,
        headers: {
          ...headers,
          "Access-Control-Allow-Methods": "POST, OPTIONS",
          "Access-Control-Allow-Headers":
            "Content-Type, Accept, MCP-Protocol-Version, MCP-Session-Id",
        },
      });
    // JSON-only stateless transport has no server-initiated stream.
    if (request.method !== "POST")
      return new Response(null, {
        status: 405,
        headers: { ...headers, Allow: "POST, OPTIONS" },
      });
    const client = request.headers.get("CF-Connecting-IP") || "local";
    const { success } = await env.REQUESTS.limit({ key: client });
    if (!success)
      return new Response("Retry later", {
        status: 429,
        headers: { ...headers, "Retry-After": "60" },
      });
    if (Number(request.headers.get("Content-Length")) > 32768)
      return new Response(null, { status: 413, headers });
    const transport = new WebStandardStreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
      enableJsonResponse: true,
      maxRequestBodySize: 32768,
    });
    const server = createServer();
    try {
      await server.connect(transport);
      const response = await transport.handleRequest(request);
      const out = new Response(response.body, response);
      for (const [k, v] of Object.entries(headers)) out.headers.set(k, v);
      return out;
    } catch {
      return new Response("Request unavailable", { status: 500, headers });
    } finally {
      await server.close();
    }
  },
};
