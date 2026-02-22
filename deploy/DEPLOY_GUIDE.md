# LanguageVoice Cloud Deployment Guide (Vast.ai)

## Step 1: Rent GPU Instance

On [Vast.ai](https://vast.ai/):

- **GPU**: RTX 4090 (24GB) or RTX 3090 (24GB)
- **Docker Image**: `nvidia/cuda:12.4.0-devel-ubuntu22.04`
- **Disk**: >= 40GB
- **Expose port**: 8000

## Step 2: Upload Code

```bash
ssh -p PORT root@VAST_IP
git clone YOUR_REPO /workspace/LanguageVoice
```

## Step 3: Generate API Secret

```bash
export LANGUAGEVOICE_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
echo "Secret: $LANGUAGEVOICE_SECRET"
```

Save this value - the frontend needs it.

## Step 4: Build and Run

```bash
cd /workspace/LanguageVoice

# Set env vars
export LLM_BASE_URL="https://api.chr1.com/v1"
export LLM_MODEL="gemini-2.5-flash"

# Build and start
cd deploy
docker compose up -d --build
```

First startup downloads TTS/STT models (~4GB), takes a few minutes.

## Step 5: Verify

```bash
# No secret needed for /health
curl http://localhost:8000/health

# Secret required for other endpoints
curl -H "X-LanguageVoice-Secret: $LANGUAGEVOICE_SECRET" \
  http://localhost:8000/debug/llm-test
```

## Step 6: Configure Frontend

In the desktop app settings:
1. **Server URL**: `http://VAST_IP:MAPPED_PORT`
2. **API Secret**: value from Step 3

## Useful Commands

```bash
docker logs -f languagevoice-backend-1
docker restart languagevoice-backend-1
nvidia-smi
```

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| /health returns 500 | Models still loading | Wait 2-5 min, check docker logs |
| 401 Unauthorized | Secret mismatch | Check frontend API Secret setting |
| TTS returns 503 | GPU busy | Wait and retry |
| Model download stuck | HuggingFace network | Set HF_ENDPOINT env var for mirror |
