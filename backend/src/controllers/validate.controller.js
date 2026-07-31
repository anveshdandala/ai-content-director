import { prisma } from "../config/prisma.js";

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

export async function validateDraft(req, res) {
  const { draftDescription, imageBase64, mimeType, videoUrl, platform, contentType } = req.body;

  if (!draftDescription && !imageBase64 && !videoUrl) {
    return res
      .status(400)
      .json({ error: true, message: "draftDescription, imageBase64, or videoUrl is required" });
  }

  const userId = req.user.id;
  const t0 = Date.now();
  const label = videoUrl ? "video" : imageBase64 ? "image" : "text";
  console.log(`[validate] start  type=${label}`);

  // --- call AI service ---
  let aiRes;
  try {
    aiRes = await fetch(`${AI_SERVICE_URL}/validate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        draftDescription,
        imageBase64: imageBase64 || undefined,
        mimeType: mimeType || undefined,
        videoUrl: videoUrl || undefined,
        platform: platform || undefined,
        contentType: contentType || undefined,
      }),
    });
  } catch (err) {
    console.error(`[validate] AI service unreachable after ${Date.now() - t0}ms:`, err.message);
    return res.status(502).json({ error: true, message: "AI service is unavailable" });
  }

  console.log(`[validate] AI responded  status=${aiRes.status}  elapsed=${Date.now() - t0}ms`);

  // --- parse response ---
  let data;
  try {
    data = await aiRes.json();
  } catch {
    const text = await aiRes.text().catch(() => "");
    console.error(`[validate] AI returned non-JSON (${aiRes.status}):`, text.slice(0, 400));
    return res.status(502).json({
      error: true,
      message: "AI service returned an unexpected response",
      detail: text.slice(0, 200),
    });
  }

  if (!aiRes.ok) {
    console.error(`[validate] AI error ${aiRes.status}:`, JSON.stringify(data).slice(0, 400));
    return res.status(aiRes.status).json({ error: true, message: data?.detail || "AI service error" });
  }

  // --- persist ---
  try {
    await prisma.generation.create({
      data: {
        userId,
        type: "validate",
        input: JSON.stringify({
          draftDescription,
          imageUrl: imageBase64?.startsWith("http") ? imageBase64 : undefined,
          videoUrl: videoUrl || undefined,
          hasImage: !!imageBase64,
          hasVideo: !!videoUrl,
          platform,
          contentType,
        }),
        output: JSON.stringify(data),
      },
    });
  } catch (dbErr) {
    // Non-fatal — log but still return the AI result
    console.error("[validate] DB persist failed:", dbErr.message);
  }

  console.log(`[validate] done  elapsed=${Date.now() - t0}ms`);
  return res.status(200).json(data);
}

