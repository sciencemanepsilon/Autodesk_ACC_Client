"""Strategy patterns for pagination and retry logic."""
import logging, requests, time
from abc import ABC, abstractmethod
from typing import Optional, Callable, Any, Dict
from ..core.exceptions import RateLimitError, APIError

logger = logging.getLogger(__name__)


class RetryStrategy(ABC):
    @abstractmethod
    def execute(self, func: Callable, *args, **kwargs) -> Any:
        pass


class ExponentialBackoffRetry(RetryStrategy):
    """Retry with exponential backoff for handling transient failures."""

    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    def execute(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with exponential backoff retry.    
        Returns: Function result
        Raises: APIError: If all retries are exhausted
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try: return func(*args, **kwargs)
            except RateLimitError as e:
                if e.retry_after:
                    delay = min(e.retry_after, self.max_delay)
                    logger.warning(f"Rate limited, waiting {delay} seconds")
                    time.sleep(delay)
                else:
                    delay = self._calculate_delay(attempt)
                    logger.warning(f"Rate limited, retrying in {delay} seconds (attempt {attempt + 1})")
                    time.sleep(delay)
                last_exception = e
            except (requests.RequestException, APIError) as e: #Handle other transient errors
                if attempt == self.max_retries:
                    logger.error(f"Max retries exceeded: {e}")
                    raise
                delay = self._calculate_delay(attempt)
                logger.warning(f"Request failed, retrying in {delay} seconds (attempt {attempt + 1}): {e}")
                time.sleep(delay)
                last_exception = e
    
        # If we get here, all retries are exhausted
        raise APIError(f"All retry attempts failed") from last_exception
    

    def _calculate_delay(self, attempt: int) -> float:
        delay = min(self.base_delay * (2 ** attempt), self.max_delay)
        import random #Add random deviation to prevent multiple threads delaying same time
        return delay + random.uniform(0, delay * 0.1)





class PaginationStrategy(ABC):
    @abstractmethod
    def paginate(self, fetch_func: Callable, **kwargs) -> list:
        pass

class OffsetPaginationStrategy(PaginationStrategy):
    """Pagination using offset/limit parameters."""
    
    def __init__(self, page_size:int = 100, max_pages:Optional[int] = None):
        """page_size: Number of items per page
        max_pages: Maximum number of pages to fetch (None for unlimited)
        """
        self.page_size = page_size
        self.max_pages = max_pages
    

    def paginate(self, fetch_func: Callable, **kwargs) -> list:
        """fetch_func: Function to fetch a page of results
        **kwargs: Additional arguments for fetch function 
        Returns: List of all paginated results
        """
        page, all_results, offset = (0,[],0)
        
        while self.max_pages is None or page < self.max_pages:
            page_results = fetch_func(offset=offset, limit=self.page_size, **kwargs)
            if not page_results: break
            all_results.extend(page_results)
            
            # Check if we got a full page
            if len(page_results) < self.page_size: break
            page += 1
            offset += self.page_size            
            logger.debug(f"Fetched page {page} with {len(page_results)} items")
        logger.info(f"Paginated through {page} pages, total items: {len(all_results)}")
        return all_results


class CursorPaginationStrategy(PaginationStrategy):
    """Pagination using cursor/token based approach."""
    
    def __init__(self, page_size: int = 100):
        self.page_size = page_size
    

    def paginate(self, fetch_func: Callable, **kwargs) -> list:
        """fetch_func: Function to fetch a page of results
        **kwargs: Additional arguments for fetch function    
        Returns: List of all paginated results
        """
        page, all_results, cursor = (0,[],None)
        
        while True:
            response = fetch_func(cursor=cursor, limit=self.page_size, **kwargs)
            if isinstance(response, dict):
                page_results = response.get('data', [])
                cursor = response.get('next_cursor') or response.get('pagination', {}).get('cursor')
            else:
                page_results = response
                cursor = None
            if not page_results: break

            page += 1
            all_results.extend(page_results)
            logger.debug(f"Fetched page {page} with {len(page_results)} items")
            if not cursor: break
        
        logger.info(f"Paginated through {page} pages, total items: {len(all_results)}")
        return all_results