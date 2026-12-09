// app/api/test-engine/route.ts

import { NextResponse } from "next/server";

export async function GET() {
  const url = `${process.env.PLAGIARISM_ENGINE_URL}/health`;

  try {
    const response = await fetch(url, {
      signal: AbortSignal.timeout(20000),
    });

    return NextResponse.json({
      success: true,
      status: response.status,
      body: await response.text(),
    });
  } catch (error) {
    const e = error as Error & { cause?: Error };

    return NextResponse.json({
      success: false,
      error: e.message,
      cause: e.cause?.message,
      code: (e.cause as NodeJS.ErrnoException)?.code,
    }, { status: 500 });
  }
}