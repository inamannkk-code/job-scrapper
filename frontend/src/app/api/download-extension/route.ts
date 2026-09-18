import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";

export async function GET() {
  try {
    // 1. First priority: Serve pre-packaged static ZIP directly from public folder
    const publicZipPath = path.join(process.cwd(), "public", "job-scraper-extension.zip");
    if (fs.existsSync(publicZipPath)) {
      const fileBuffer = fs.readFileSync(publicZipPath);
      return new NextResponse(fileBuffer, {
        status: 200,
        headers: {
          "Content-Type": "application/zip",
          "Content-Disposition": 'attachment; filename="universal-job-collector-extension.zip"',
          "Cache-Control": "public, max-age=3600",
        },
      });
    }

    // 2. Fallback to backend service if static file is missing
    const backendInternal =
      process.env.BACKEND_INTERNAL_URL ||
      process.env.BACKEND_URL ||
      "http://backend:8000";

    const cleanBase = backendInternal.replace(/\/+$/, "");
    const targetUrl = cleanBase.endsWith("/api/v1")
      ? `${cleanBase}/extension/download`
      : `${cleanBase}/api/v1/extension/download`;

    const res = await fetch(targetUrl, { cache: "no-store" });
    if (!res.ok) {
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
    console.error("Error serving extension download:", err);
    return NextResponse.json(
      { error: `Download Error: ${err.message}` },
      { status: 500 }
    );
  }
}
