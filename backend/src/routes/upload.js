import { Router } from "express";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";
import { S3Client, PutObjectCommand } from "@aws-sdk/client-s3";
import { authenticate } from "../middlewares/auth.middleware.js";

const router = Router();

const r2 = new S3Client({
  region: "auto",
  endpoint: process.env.R2_ENDPOINT, // from Cloudflare dashboard
  credentials: {
    accessKeyId: process.env.R2_ACCESS_KEY_ID,
    secretAccessKey: process.env.R2_SECRET_ACCESS_KEY,
  },
});

router.post("/get-upload-url", authenticate, async (req, res) => {
  try {
    const { fileName, fileType, imageBase64, mimeType } = req.body;

    // Mode 2: Direct server-side upload of base64 data
    if (imageBase64 && mimeType) {
      const fileExtension = mimeType.split("/")[1] || "png";
      const actualFileName = `${Date.now()}.${fileExtension}`;
      const key = `uploads/${req.user.id}/${actualFileName}`;

      const base64Data = imageBase64.replace(/^data:[^;]+;base64,/, "");

      const command = new PutObjectCommand({
        Bucket: process.env.R2_BUCKET_NAME,
        Key: key,
        ContentType: mimeType,
        Body: Buffer.from(base64Data, "base64"),
      });

      // Upload directly from backend to R2
      await r2.send(command);
      
      const publicUrl = `${process.env.R2_PUBLIC_URL}/${key}`;
      return res.json({ publicUrl, key });
    }

    // Mode 1: Presigned PUT URL for direct client-side upload
    if (fileName && fileType) {
      const key = `uploads/${req.user.id}/${Date.now()}-${fileName}`;

      const command = new PutObjectCommand({
        Bucket: process.env.R2_BUCKET_NAME,
        Key: key,
        ContentType: fileType,
      });

      const signedUrl = await getSignedUrl(r2, command, { expiresIn: 60 });
      const publicUrl = `${process.env.R2_PUBLIC_URL}/${key}`;

      return res.json({ signedUrl, publicUrl, key });
    }

    return res.status(400).json({ 
      error: true, 
      message: "Invalid request. Provide either (fileName and fileType) for presigned URL OR (imageBase64 and mimeType) for direct upload." 
    });

  } catch (error) {
    console.error("Error in upload endpoint:", error);
    res.status(500).json({ error: true, message: "Failed to upload or generate signed URL" });
  }
});

export default router;