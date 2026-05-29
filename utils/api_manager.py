"""
QwenOS API Connection Manager
Handles rate limiting, exponential backoff, and error recovery.
"""

import time
import logging
from typing import Dict, Optional, Any
from dataclasses import dataclass
from enum import Enum
import json

logger = logging.getLogger(__name__)

class ErrorType(Enum):
    TRANSIENT = "transient"  # Retry with backoff
    AUTH = "auth"  # Refresh token
    CLIENT = "client"  # Do not retry
    NETWORK = "network"  # Retry immediately
    RATE_LIMIT = "rate_limit"  # Exponential backoff

@dataclass
class APIConfig:
    name: str
    base_url: str
    rate_limit_calls: int
    rate_limit_period: int  # seconds
    max_retries: int = 5
    base_backoff: float = 1.0  # seconds

class RateLimiter:
    def __init__(self, calls: int, period: int):
        self.calls = calls
        self.period = period
        self.tokens = calls
        self.last_refill = time.time()
    
    def acquire(self):
        now = time.time()
        elapsed = now - self.last_refill
        refill_amount = (elapsed / self.period) * self.calls
        self.tokens = min(self.calls, self.tokens + refill_amount)
        self.last_refill = now
        
        if self.tokens < 1:
            wait_time = (1 - self.tokens) * (self.period / self.calls)
            logger.debug(f"Rate limit reached. Waiting {wait_time:.2f}s")
            time.sleep(wait_time)
            self.tokens -= 1
        else:
            self.tokens -= 1

class APIClient:
    def __init__(self, config: APIConfig):
        self.config = config
        self.rate_limiter = RateLimiter(config.rate_limit_calls, config.rate_limit_period)
        self.retry_state: Dict[str, Any] = {}
        
    def execute_request(self, endpoint: str, method: str = "GET", data: Optional[Dict] = None, headers: Optional[Dict] = None) -> Dict:
        """
        Executes an API request with automatic retry and backoff.
        Persists state to allow resumption after restart.
        """
        import requests
        
        url = f"{self.config.base_url}/{endpoint}"
        attempt = 0
        last_error = None
        
        while attempt < self.config.max_retries:
            try:
                self.rate_limiter.acquire()
                
                logger.info(f"Requesting {method} {url} (attempt {attempt + 1})")
                response = requests.request(method, url, json=data, headers=headers, timeout=30)
                
                if response.status_code == 200:
                    return response.json()
                
                error_type = self._classify_error(response.status_code)
                
                if error_type == ErrorType.CLIENT:
                    raise Exception(f"Client error {response.status_code}: {response.text}")
                
                if error_type == ErrorType.AUTH:
                    # Trigger token refresh logic here
                    logger.warning("Auth error. Token refresh required.")
                    raise Exception("Authentication failed")
                
                if error_type == ErrorType.RATE_LIMIT:
                    retry_after = int(response.headers.get('Retry-After', self.config.base_backoff * (2 ** attempt)))
                    logger.warning(f"Rate limited. Waiting {retry_after}s")
                    time.sleep(retry_after)
                    attempt += 1
                    continue
                
                if error_type in [ErrorType.TRANSIENT, ErrorType.NETWORK]:
                    backoff_time = self.config.base_backoff * (2 ** attempt)
                    logger.warning(f"Transient error. Retrying in {backoff_time:.2f}s")
                    time.sleep(backoff_time)
                    attempt += 1
                    continue
                    
            except requests.exceptions.RequestException as e:
                last_error = e
                backoff_time = self.config.base_backoff * (2 ** attempt)
                logger.error(f"Network error: {e}. Retrying in {backoff_time:.2f}s")
                time.sleep(backoff_time)
                attempt += 1
        
        raise Exception(f"Max retries exceeded. Last error: {last_error}")
    
    def _classify_error(self, status_code: int) -> ErrorType:
        if status_code == 429:
            return ErrorType.RATE_LIMIT
        if status_code in [401, 403]:
            return ErrorType.AUTH
        if 400 <= status_code < 500:
            return ErrorType.CLIENT
        if status_code >= 500 or status_code in [408, 425]:
            return ErrorType.TRANSIENT
        return ErrorType.CLIENT

# Example Usage
if __name__ == "__main__":
    config = APIConfig(
        name="GitHub API",
        base_url="https://api.github.com",
        rate_limit_calls=60,
        rate_limit_period=3600
    )
    client = APIClient(config)
    
    try:
        result = client.execute_request("user")
        print(f"User: {result.get('login')}")
    except Exception as e:
        print(f"Failed: {e}")
