# High-level Specification: Telegram Agentic AI Platform

## 1. Project Overview
The Telegram Agentic AI Platform is a real-time information processing and intelligence system designed to ingest, categorize, and synthesize content from a user's Telegram ecosystem. It transforms a flood of raw messages into actionable, high-signal information through an autonomous, multi-agent pipeline.

## 2. System Architecture
The platform is built on a distributed, durable orchestration layer featuring **LangGraph** for flexible agentic decision-making and **Temporal** for reliable, stateful execution.

### Ingestion Tier
- **Harvester Service**: Connects via **MTProto** (Telegram client protocol) to live-stream messages from subscribed channels.
- **Durable Ingestion Buffer**: Ensures no message is missed during high-frequency bursts.

### Agentic Intelligence Tier (Orchestrated by LangGraph)
1. **Parser Agent**: 
   - **Responsibility**: Fast identification of message "content type."
   - **Detection**: YouTube/Vimeo links, article URLs, price/deal keywords, image/video-only posts, long-form text.
2. **Classifier & Enricher Agents**:
   - **Responsibility**: Deep semantic analysis and data retrieval.
   - **Enrichment**: Scrapes full article text, fetches YouTube transcripts, and performs historical price comparisons for deal verification.
   - **Models**: Uses **Claude 3.5 Sonnet** for nuanced understanding.
3. **Summarizer Agent**:
   - **Responsibility**: Context-aware compression.
   - **Outputs**: Generates "TL;DRs" tailored to the content (e.g., bulleted lists for news, specs/prices for deals, key takeaways for articles).
4. **Curator Agent**:
   - **Responsibility**: Value assessment and routing.
   - **Logic**: Assigns scores based on user-defined priorities and routes processed intelligence to specific dashboards or notification channels.

### Persistence & Search
- **Vector Store (ChromaDB/Pinecone)**: Stores embeddings of all processed content.
- **Semantic Search API**: Allows users to query the history using natural language (e.g., "Find all news about AI GPUs from the last two weeks").

## 3. Visualization: Dashboards
The intelligence is delivered through four specialized dashboards:
- **Deals Dashboard**: Displays current, high-value deals with expiry alerts and price history.
- **News Digest**: Chronological stream of summarized news items, grouped by topic.
- **Video Queue**: A list of YouTube/Video content with 1-paragraph summaries and "watch-worthy" scores.
- **Top Picks**: A high-signal feed of the most critical updates across all categories.

## 4. Technical Stack
- **Languages**: Python (Backend/Agents).
- **Orchestration**: LangGraph (Agentic Flows), Temporal (Durable Workflows).
- **AI Models**: Claude 3.5 Sonnet, OpenAI Embeddings.
- **Protocols**: MTProto (Telethon/Pyrogram).
- **Search**: Vector database with RAG (Retrieval-Augmented Generation).
