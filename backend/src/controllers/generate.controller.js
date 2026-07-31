import { prisma } from "../config/prisma.js";

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || "http://localhost:8000";

export async function generateGuide(req, res) {
  const { idea, contentType, platform } = req.body;

  console.log("reached generate")
  if (!idea) {
    return res.status(400).json({ error: true, message: "idea is required" });
  }

  const userId = req.user.id;

  let aiRes;
  try {
    aiRes = await fetch(`${AI_SERVICE_URL}/guide`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ idea, contentType, platform }),
    });
  } catch (err) {
    console.error("AI service unreachable:", err.message);
    return res.status(502).json({ error: true, message: "AI service is unavailable" });
  }

  let data;
  try {
    data = await aiRes.json();
  } catch {
    const text = await aiRes.text().catch(() => "");
    console.error("AI service returned non-JSON:", text);
    return res.status(502).json({ error: true, message: "AI service returned an unexpected response", detail: text.slice(0, 200) });
  }

  if (aiRes.ok) {
    await prisma.generation.create({
      data: {
        userId,
        type: "guide",
        input: JSON.stringify({ idea, contentType, platform }),
        output: JSON.stringify(data),
      },
    });
  }

  return res.status(aiRes.status).json(data);
}
