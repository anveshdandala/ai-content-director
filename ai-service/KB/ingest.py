# knowledge_base/ingest.py
# pyrefly: ignore [missing-import]
import chromadb
from pathlib import Path
# pyrefly: ignore [missing-import]
from sentence_transformers import SentenceTransformer
import pandas as pd

embedder = SentenceTransformer("all-MiniLM-L6-v2")

SCRIPT_DIR = Path(__file__).resolve().parent
client = chromadb.PersistentClient(path=str(SCRIPT_DIR / "chroma_db"))

def _add_chunks(collection, chunks: list[dict]):
    """Embed and upsert a list of {id, text, metadata} dicts."""
    if not chunks:
        return
    texts = [c["text"] for c in chunks]
    ids = [c["id"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    embeddings = embedder.encode(texts, show_progress_bar=False).tolist()
    collection.upsert(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)


def _already_ingested(collection, source: str) -> bool:
    existing = collection.get(where={"source": source}, limit=1)
    return bool(existing and existing["ids"])


# ---------------------------------------------------------------------------
# Viral / Cleaned_Viral Social Media Trends
# Columns: Post_ID, [Post_Date], Platform, Hashtag, Content_Type, Region,
#          Views, Likes, Shares, Comments, Engagement_Level
# Strategy: group by Platform × Content_Type × Hashtag → one summary chunk
# ---------------------------------------------------------------------------

def ingest_viral_trends(filepath: Path, collection):
    source_key = filepath.name
    if _already_ingested(collection, source_key):
        print(f"Skipping '{filepath.name}' (already ingested)")
        return

    print(f"Ingesting '{filepath.name}' as aggregated trend summaries...")
    df = pd.read_csv(filepath)

    # Normalise column names to lower-snake
    df.columns = [c.strip().replace(" ", "_").lower() for c in df.columns]

    numeric_cols = ["views", "likes", "shares", "comments"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    group_cols = [c for c in ["platform", "content_type", "hashtag"] if c in df.columns]
    if not group_cols:
        print(f"  No grouping columns found — skipping {filepath.name}")
        return

    agg = {col: ["mean", "max", "count"] for col in numeric_cols if col in df.columns}
    grouped = df.groupby(group_cols).agg(agg).reset_index()
    grouped.columns = ["_".join(c).strip("_") for c in grouped.columns]

    chunks = []
    for _, row in grouped.iterrows():
        parts = []
        for col in group_cols:
            parts.append(f"{col.replace('_', ' ').title()}: {row[col]}")

        for metric in numeric_cols:
            mean_col = f"{metric}_mean"
            max_col = f"{metric}_max"
            count_col = f"{metric}_count"
            if mean_col in row:
                parts.append(
                    f"Avg {metric}: {int(row[mean_col]):,}  |  "
                    f"Peak {metric}: {int(row[max_col]):,}  |  "
                    f"Posts sampled: {int(row[count_col])}"
                )

        # Engagement distribution if column exists
        if "engagement_level" in df.columns:
            subset = df.copy()
            for col in group_cols:
                subset = subset[subset[col] == row[col]]
            dist = subset["engagement_level"].value_counts(normalize=True).mul(100).round(1)
            dist_str = ", ".join([f"{k} {v}%" for k, v in dist.items()])
            parts.append(f"Engagement distribution: {dist_str}")

        text = "\n".join(parts)
        chunk_id = "_".join(str(row[col]) for col in group_cols).replace("#", "").replace(" ", "_")
        chunks.append({
            "id": f"{source_key}__{chunk_id}",
            "text": text,
            "metadata": {"source": source_key},
        })

    _add_chunks(collection, chunks)
    print(f"  → {len(chunks)} aggregated chunks ingested from {filepath.name}")


# ---------------------------------------------------------------------------
# Social Media Advertising
# Columns: Campaign_ID, Target_Audience, Campaign_Goal, Duration,
#          Channel_Used, Conversion_Rate, Acquisition_Cost, ROI,
#          Location, Language, Clicks, Impressions, Engagement_Score,
#          Customer_Segment, Date, Company
# Strategy: group by Channel_Used × Campaign_Goal × Customer_Segment
# ---------------------------------------------------------------------------

def ingest_advertising(filepath: Path, collection):
    source_key = filepath.name
    if _already_ingested(collection, source_key):
        print(f"Skipping '{filepath.name}' (already ingested)")
        return

    print(f"Ingesting '{filepath.name}' as aggregated ad summaries...")
    df = pd.read_csv(filepath)
    df.columns = [c.strip().replace(" ", "_").lower() for c in df.columns]

    # Clean currency columns
    for col in ["acquisition_cost"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.replace("$", "", regex=False).str.replace(",", "").str.strip()
            df[col] = pd.to_numeric(df[col], errors="coerce")

    numeric_cols = ["conversion_rate", "roi", "clicks", "impressions", "engagement_score", "acquisition_cost"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    group_cols = [c for c in ["channel_used", "campaign_goal", "customer_segment"] if c in df.columns]
    if not group_cols:
        print(f"  No grouping columns found — skipping {filepath.name}")
        return

    agg = {col: "mean" for col in numeric_cols if col in df.columns}
    grouped = df.groupby(group_cols).agg(agg).reset_index()

    chunks = []
    for _, row in grouped.iterrows():
        parts = []
        for col in group_cols:
            parts.append(f"{col.replace('_', ' ').title()}: {row[col]}")
        for metric in numeric_cols:
            if metric in row and pd.notna(row[metric]):
                val = row[metric]
                if metric in ("conversion_rate",):
                    parts.append(f"Avg {metric.replace('_',' ')}: {val:.2%}")
                elif metric in ("acquisition_cost",):
                    parts.append(f"Avg {metric.replace('_',' ')}: ${val:.2f}")
                else:
                    parts.append(f"Avg {metric.replace('_',' ')}: {val:.2f}")
        text = "\n".join(parts)
        chunk_id = "_".join(str(row[col]) for col in group_cols).replace(" ", "_")
        chunks.append({
            "id": f"{source_key}__{chunk_id}",
            "text": text,
            "metadata": {"source": source_key},
        })

    _add_chunks(collection, chunks)
    print(f"  → {len(chunks)} aggregated chunks ingested from {filepath.name}")


# ---------------------------------------------------------------------------
# Generic CSV fallback — row-per-document (used for small/simple files)
# ---------------------------------------------------------------------------

def ingest_csv_rows(filepath: Path, collection, max_rows=5000):
    source_key = filepath.name
    if _already_ingested(collection, source_key):
        print(f"Skipping '{filepath.name}' (already ingested)")
        return

    print(f"Ingesting '{filepath.name}' as raw rows...")
    df = pd.read_csv(filepath)
    if max_rows and len(df) > max_rows:
        df = df.head(max_rows)

    chunks = []
    for idx, row in df.iterrows():
        text = "\n".join([f"{col}: {val}" for col, val in row.items()])
        chunks.append({
            "id": f"{source_key}_row_{idx}",
            "text": text,
            "metadata": {"source": source_key},
        })
    _add_chunks(collection, chunks)
    print(f"  → {len(chunks)} row chunks ingested from {filepath.name}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

REPORT_HANDLERS = {
    "Cleaned_Viral_Social_Media_Trends.csv": ingest_viral_trends,
    "Viral_Social_Media_Trends.csv": ingest_viral_trends,
    "social_media_trends.csv": ingest_viral_trends,
    "Social_Media_Advertising.csv": ingest_advertising,
}

if __name__ == "__main__":
    reports_dir = SCRIPT_DIR / "data" / "reports"
    collection = client.get_or_create_collection("report")

    for file in sorted(reports_dir.iterdir()):
        if file.suffix != ".csv":
            continue
        handler = REPORT_HANDLERS.get(file.name, None)
        if handler:
            handler(file, collection)
        else:
            print(f"No specific handler for '{file.name}' — skipping (Live.csv and unlabelled files are excluded).")

    print("\nIngestion complete.")
