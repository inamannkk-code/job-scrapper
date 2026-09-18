import { NextResponse } from "next/server";

export async function GET() {
  const backendInternal =
    process.env.BACKEND_INTERNAL_URL ||
    process.env.BACKEND_URL ||
    "http://backend:8000";

  const cleanBase = backendInternal.replace(/\/+$/, "");
  const targetUrl = cleanBase.endsWith("/api/v1")
    ? `${cleanBase}/extension/download`
    : `${cleanBase}/api/v1/extension/download`;

  try {
    const res = await fetch(targetUrl, { cache: "no-store" });
    if (!res.ok) {
      console.error(`Backend returned HTTP ${res.status} for extension download`);
      return NextResponse.json(
        { error: `Backend service status ${res.status}` },
        { status: res.status }
      );
    }

    const arrayBuffer = await res.arrayBuffer();
    return new NextResponse(arrayBuffer, {
      status: 200,
      headers: {
        "Content-Type": "application/zip",
        "Content-Disposition": 'attachment; filename="universal-job-collector-extension.zip"',
        "Cache-Control": "no-cache, no-store, must-revalidate",
      },
    });
  } catch (err: any) {
    console.error("Error proxying extension download:", err);
    return NextResponse.json(
      { error: `Internal Server Error: ${err.message}` },
      { status: 500 }
    );
  }
}
