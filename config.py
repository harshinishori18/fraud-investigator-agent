"""All settings in one place. Defaults point at Ollama running on your own laptop (free)."""
import os

BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("LLM_API_KEY", "ollama")          # Ollama ignores the key
MODEL = os.getenv("LLM_MODEL", "qwen2.5:7b")          # use qwen2.5:3b on a smaller laptop
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
MAX_STEPS = 6                                         # hard stop for the agent loop
SEED = 7
TRAIN_DAYS = 60                                       # days 0-59 train, days 60-89 test
