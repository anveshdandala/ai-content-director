export async function uploadToR2(file: File, token: string) {
    // get presigned URL from Express backend
    const { signedUrl, publicUrl } = await fetch("/api/get-upload-url", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`,
        },
        body: JSON.stringify({ fileName: file.name, fileType: file.type }),
    }).then(r => r.json());

    // upload directly to R2 (Express never sees the file bytes)
    await fetch(signedUrl, {
        method: "PUT",
        body: file,
        headers: { "Content-Type": file.type },
    });

    return publicUrl;
}
