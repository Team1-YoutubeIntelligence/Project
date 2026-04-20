"""
GroqInterface — LLM client with automatic API key rotation.

Supports up to 6 Groq API keys (GROQ_API_KEY_1 through GROQ_API_KEY_6).
On a 429 rate limit error, automatically rotates to the next available key
and retries the request. If all keys are exhausted, raises the error.

Backward compatible: falls back to single GROQ_API_KEY if no numbered keys are set.
"""

import logging
import time
from Config import GROQ_API_KEYS, GROQ_API
from groq import Groq

logger = logging.getLogger(__name__)


class GroqInterface:
    def __init__(self):
        self.keys = list(GROQ_API_KEYS) if GROQ_API_KEYS else []

        if not self.keys:
            raise ValueError(
                "No Groq API keys found. Set GROQ_API_KEY or GROQ_API_KEY_1 through GROQ_API_KEY_6."
            )

        self.current_key_index = 0
        self.clients = {i: Groq(api_key=key, max_retries=0) for i, key in enumerate(self.keys)}
        self.model = "openai/gpt-oss-20b"
        self.max_completion_tokens = 4096  # Increased from 2048 to avoid truncation
        self._exhausted_keys = set()  # keys that hit 429 this session

        logger.info(f"GroqInterface initialized with {len(self.keys)} API key(s).")

    @property
    def _active_client(self) -> Groq:
        return self.clients[self.current_key_index]

    @property
    def _active_key_label(self) -> str:
        return f"key_{self.current_key_index + 1}/{len(self.keys)}"

    def _rotate_key(self) -> bool:
        """
        Rotate to the next non-exhausted key.
        Returns True if a fresh key was found, False if all keys are exhausted.
        """
        self._exhausted_keys.add(self.current_key_index)

        for _ in range(len(self.keys)):
            self.current_key_index = (self.current_key_index + 1) % len(self.keys)
            if self.current_key_index not in self._exhausted_keys:
                logger.info(f"  Rotated to {self._active_key_label}")
                return True

        logger.warning("  All API keys exhausted (429 on every key).")
        return False

    def reset_exhausted_keys(self):
        """Reset exhausted key tracking. Call at the start of a new batch run."""
        self._exhausted_keys.clear()
        logger.info(f"  Reset key rotation — {len(self.keys)} keys available.")

    def send_prompt(self, prompt: str, return_usage: bool = False) -> str | tuple[str, dict]:
        """
        Send a prompt to Groq. On 429, automatically rotates to the next key
        and retries. Tries each key once before giving up.
        
        Args:
            prompt: The prompt text to send.
            return_usage: If True, return (content, usage_dict) with actual token counts.
        
        Returns:
            str: The response content (if return_usage=False)
            tuple[str, dict]: (content, {"prompt_tokens": int, "completion_tokens": int, "total_tokens": int})
            
        Raises:
            RuntimeError: On API errors or if response was truncated due to token limit.
        """
        attempts = 0
        max_attempts = len(self.keys)

        while attempts < max_attempts:
            try:
                response = self._active_client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=self.max_completion_tokens,
                    temperature=0.5,
                )
                
                choice = response.choices[0]
                finish_reason = getattr(choice, 'finish_reason', None)
                
                # Check if response was truncated
                if finish_reason == "length":
                    logger.warning(f"Response truncated due to max_tokens limit on {self._active_key_label}")
                    raise RuntimeError("Response truncated: max_tokens limit reached. Response incomplete.")
                
                content = choice.message.content
                
                if return_usage:
                    usage = response.usage
                    usage_dict = {
                        "prompt_tokens": getattr(usage, 'prompt_tokens', 0),
                        "completion_tokens": getattr(usage, 'completion_tokens', 0),
                        "total_tokens": getattr(usage, 'total_tokens', 0),
                    }
                    return content, usage_dict
                
                return content

            except Exception as e:
                error_str = str(e)
                
                # Re-raise truncation errors without rotation
                if "truncated" in error_str.lower():
                    raise

                # Detect rate limit (429)
                if "429" in error_str or "rate_limit" in error_str or "quota" in error_str.lower():
                    logger.warning(f"  Rate limited on {self._active_key_label}: {error_str[:120]}")

                    if self._rotate_key():
                        attempts += 1
                        time.sleep(1)  # brief pause before trying next key
                        continue
                    else:
                        # All keys exhausted
                        raise RuntimeError(
                            f"All {len(self.keys)} Groq API keys rate-limited. "
                            f"Try again later or add more keys."
                        )

                # Non-rate-limit error — don't rotate, just raise
                raise RuntimeError(f"Groq API error: {error_str}")

        raise RuntimeError(f"Failed after trying all {len(self.keys)} API keys.")
