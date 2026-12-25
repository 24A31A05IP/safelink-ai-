const stripProxyPrefix = (path) => {
  const prefix = "/.netlify/functions/proxy";
  return path.startsWith(prefix) ? path.slice(prefix.length) || "/" : path;
};

const textResponse = (statusCode, message) => ({
  statusCode,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ error: message }),
});

exports.handler = async (event) => {
  const backendUrl = process.env.RENDER_BACKEND_URL;
  if (!backendUrl) {
    return textResponse(500, "RENDER_BACKEND_URL is not configured in Netlify.");
  }

  let target;
  try {
    const path = stripProxyPrefix(event.path || "/");
    target = new URL(path, backendUrl.endsWith("/") ? backendUrl : `${backendUrl}/`);
    if (event.rawQueryString) {
      target.search = event.rawQueryString;
    }
  } catch {
    return textResponse(500, "RENDER_BACKEND_URL is invalid.");
  }

  const headers = {};
  for (const [name, value] of Object.entries(event.headers || {})) {
    const lowerName = name.toLowerCase();
    if (!["host", "content-length", "connection", "accept-encoding"].includes(lowerName)) {
      headers[name] = value;
    }
  }

  let body;
  if (event.body) {
    body = event.isBase64Encoded
      ? Buffer.from(event.body, "base64")
      : event.body;
  }

  try {
    const response = await fetch(target, {
      method: event.httpMethod || "GET",
      headers,
      body: event.httpMethod === "GET" || event.httpMethod === "HEAD" ? undefined : body,
    });
    const responseBody = Buffer.from(await response.arrayBuffer());
    const contentType = response.headers.get("content-type") || "";
    const isText = /^(text\/|application\/(?:json|xml|javascript|x-www-form-urlencoded))/.test(contentType);
    const responseHeaders = {};

    for (const [name, value] of response.headers.entries()) {
      const lowerName = name.toLowerCase();
      if (!["content-length", "transfer-encoding", "connection"].includes(lowerName)) {
        responseHeaders[name] = value;
      }
    }

    return {
      statusCode: response.status,
      headers: responseHeaders,
      body: isText ? responseBody.toString("utf8") : responseBody.toString("base64"),
      isBase64Encoded: !isText,
    };
  } catch (error) {
    return textResponse(502, `Render backend is unavailable: ${error.message}`);
  }
};
