from concurrent.futures import ThreadPoolExecutor, as_completed
import errno
import json
import math
import os
import requests
import tempfile
import threading
import time

API_URL = 'https://db.ygoprodeck.com/api/v7/cardinfo.php'
REQUEST_TIMEOUT = 30
API_REQUEST_TIMEOUT = 60
RETRY_BACKOFF_BASE = 1

# YGOPRODeck API rate limit is 20 requests/second.
# Adjust RATE_LIMIT_PER_SECOND if YGOPRODeck changes its limit;
# effective rate and default worker count are calculated from it automatically.
RATE_LIMIT_PER_SECOND = 20
RATE_LIMIT_SAFETY_FACTOR = 0.85
ESTIMATED_REQUEST_LATENCY = 0.3
MIN_WORKERS = 1
MAX_WORKERS = 10


def calculate_effective_rate_limit(rate_limit_per_second=RATE_LIMIT_PER_SECOND):
    return rate_limit_per_second * RATE_LIMIT_SAFETY_FACTOR


def calculate_optimal_workers(
    rate_limit_per_second=RATE_LIMIT_PER_SECOND,
    estimated_latency=ESTIMATED_REQUEST_LATENCY,
    min_workers=MIN_WORKERS,
    max_workers=MAX_WORKERS,
):
    """Calculate optimal worker count via Little's Law: ceil(effective_rate * latency),
    clamped to [min_workers, max_workers].
    """
    effective_rate = calculate_effective_rate_limit(rate_limit_per_second)
    optimal = math.ceil(effective_rate * estimated_latency)
    return max(min_workers, min(max_workers, optimal))


DEFAULT_WORKERS = calculate_optimal_workers()


def check_valid_directory(images_save_location):
    """This function check if the given directory is valid (writeable)
    
    for saving downloaded images
    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
    
    Authors:
        Nguyen Dinh Dung
    """
    try:
        if not os.path.exists(images_save_location):
            os.makedirs(images_save_location)
        testfile = tempfile.TemporaryFile(dir=images_save_location)
        testfile.close()
    except PermissionError:
        print("The program does not have permission to write at the destination folder.")
        raise
    except OSError as e:
        print(f"OS error: {e}")
        raise
    

def _get_retry_delay(attempt, error):
    delay = RETRY_BACKOFF_BASE * (2 ** attempt)
    if (
        isinstance(error, requests.HTTPError)
        and error.response is not None
        and error.response.status_code == 429
    ):
        retry_after = error.response.headers.get('Retry-After')
        if retry_after is not None:
            try:
                delay = max(delay, float(retry_after))
            except ValueError:
                pass
    return delay


class _RateLimiter:
    def __init__(self, rate_per_second):
        if rate_per_second <= 0:
            raise ValueError("rate_per_second must be positive")
        self._interval = 1.0 / rate_per_second
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def acquire(self):
        with self._lock:
            now = time.monotonic()
            if now < self._next_allowed:
                wait_time = self._next_allowed - now
                self._next_allowed += self._interval
            else:
                wait_time = 0.0
                self._next_allowed = now + self._interval
        if wait_time > 0:
            time.sleep(wait_time)

    def penalize(self, delay):
        with self._lock:
            target = time.monotonic() + delay
            self._next_allowed = max(self._next_allowed, target)


def _download_single_image(
    session,
    rate_limiter,
    print_lock,
    images_save_location,
    attempts,
    image_id,
    card_name,
    url,
    card_type=None,
):
    for attempt in range(attempts):
        try:
            rate_limiter.acquire()
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            content_type = response.headers.get('Content-Type', '')
            if content_type.lower().startswith(('text/', 'application/json')):
                raise ValueError(f"Unexpected Content-Type: {content_type}")
            if not response.content:
                raise ValueError("Empty image response")
            destination = os.path.join(images_save_location, f'{image_id}.jpg')
            with open(destination, 'wb') as img_f:
                img_f.write(response.content)
            with print_lock:
                if card_type is not None:
                    print(f"{image_id} Downloaded HD image for {card_type} card: {card_name}")
                else:
                    print(f"{image_id} Downloaded HD image for card: {card_name}")
            return (True, None)
        except Exception as e:
            with print_lock:
                if card_type is not None:
                    print(f"{image_id} Some error occured while downloading {card_type} card: {card_name}")
                else:
                    print(f"{image_id} Some error occurred while downloading card: {card_name}")
                print(e)
            delay = _get_retry_delay(attempt, e)
            if (
                isinstance(e, requests.HTTPError)
                and e.response is not None
                and e.response.status_code == 429
            ):
                rate_limiter.penalize(delay)
            if attempt == attempts - 1:
                return (False, (image_id, card_name))
            time.sleep(delay)
    return (False, (image_id, card_name))


def _download_images_parallel(
    images_save_location,
    attempts,
    items,
    max_workers=DEFAULT_WORKERS,
    rate_limit_per_second=RATE_LIMIT_PER_SECOND,
):
    workers = max(MIN_WORKERS, min(MAX_WORKERS, max_workers))
    if not items:
        print("DONE!")
        return (0, 0, [])

    rate_limiter = _RateLimiter(calculate_effective_rate_limit(rate_limit_per_second))
    print_lock = threading.Lock()
    thread_local = threading.local()
    sessions = []
    sessions_lock = threading.Lock()

    def get_session():
        session = getattr(thread_local, 'session', None)
        if session is None:
            session = requests.Session()
            thread_local.session = session
            with sessions_lock:
                sessions.append(session)
        return session

    def worker(item):
        image_id, card_name, url, card_type = item
        return _download_single_image(
            get_session(),
            rate_limiter,
            print_lock,
            images_save_location,
            attempts,
            image_id,
            card_name,
            url,
            card_type,
        )

    success_count = 0
    failure_card_image_ids = []
    executor = ThreadPoolExecutor(max_workers=workers)
    interrupted = False
    try:
        futures = [executor.submit(worker, item) for item in items]
        for future in as_completed(futures):
            ok, failed_item = future.result()
            if ok:
                success_count += 1
            else:
                failure_card_image_ids.append(failed_item)
    except KeyboardInterrupt:
        interrupted = True
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        if not interrupted:
            executor.shutdown(wait=True)
            for session in sessions:
                session.close()

    print("DONE!")
    return (success_count, len(failure_card_image_ids), failure_card_image_ids)


def _fetch_card_data(attempts=3):
    total_attempts = max(1, attempts)
    for attempt in range(total_attempts):
        try:
            response = requests.get(API_URL, timeout=API_REQUEST_TIMEOUT)
            response.raise_for_status()
            return response.json()['data']
        except Exception as e:
            print(f"Error fetching card list from API (attempt {attempt + 1}/{total_attempts}): {e}")
            if attempt == total_attempts - 1:
                raise
            time.sleep(_get_retry_delay(attempt, e))


def download_all(images_save_location, attempts, max_workers=DEFAULT_WORKERS):
    """This function download all HD card images from YGOPRODeck and save it
    to the given directory

    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
        attempts (int): Maximum number of download attempts for an image in case of a failure
        max_workers (int): Number of worker threads to use for downloading

    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing card image ids that the program failed to download
    
    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)
        
    all_cards = _fetch_card_data(attempts)
    items = [
        (image['id'], card['name'], image['image_url'], card['type'])
        for card in all_cards
        for image in card['card_images']
    ]
    return _download_images_parallel(images_save_location, attempts, items, max_workers=max_workers)


def download_selected(images_save_location, attempts, card_image_ids, max_workers=DEFAULT_WORKERS):
    """This function download all HD card images with id in card_image_ids from YGOPRODeck 
    and save it to the given directory

    Args:
        images_save_location (str): The absolute path of the directory (folder) to save the images
        attempts (int): Maximum number of download attempts for an image in case of a failure
        card_image_ids (list): The list containing (id, card_name) tuples to download
        max_workers (int): Number of worker threads to use for downloading
    
    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing (id, card_name) tuples that the program failed to download
    
    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)

    items = [
        (id, card_name, f"https://images.ygoprodeck.com/images/cards/{id}.jpg", None)
        for id, card_name in card_image_ids
    ]
    return _download_images_parallel(images_save_location, attempts, items, max_workers=max_workers)


def get_all_card_image_ids(attempts=3):
    """Fetch all card image IDs and their card names from the YGOPRODeck API.

    Args:
        attempts (int): Maximum number of attempts to fetch the card list from the API.

    Returns:
        dict: A dict mapping card image ID (str) to card name (str).

    Authors:
        Nguyen Dinh Dung
    """
    all_cards = _fetch_card_data(attempts)
    id_to_name = {}
    for card in all_cards:
        for image in card['card_images']:
            id_to_name[str(image['id'])] = card['name']
    return id_to_name


def get_existing_card_ids(images_save_location):
    """Get the set of card image IDs already present in the target folder,
    based on .jpg file names.

    Args:
        images_save_location (str): The absolute path of the directory containing downloaded images.

    Returns:
        set: A set of card image IDs (as strings) that already exist locally.

    Authors:
        Nguyen Dinh Dung
    """
    if not os.path.isdir(images_save_location):
        return set()
    existing_ids = set()
    for filename in os.listdir(images_save_location):
        name, ext = os.path.splitext(filename)
        if ext.lower() == '.jpg':
            existing_ids.add(name)
    return existing_ids


def download_new(images_save_location, attempts, max_workers=DEFAULT_WORKERS):
    """Download only new card images that are not yet present in the target folder.

    Fetches all card image IDs from the API, compares against existing files,
    and downloads only the missing ones.

    Args:
        images_save_location (str): The absolute path of the directory to save the images.
        attempts (int): Maximum number of download attempts for an image in case of a failure.
        max_workers (int): Number of worker threads to use for downloading.

    Returns:
        tuple: A tuple containing the number of successful downloads, failure downloads,
                and a list containing card image ids that the program failed to download.

    Authors:
        Nguyen Dinh Dung
    """
    check_valid_directory(images_save_location)

    print("Fetching card list from API...")
    id_to_name = get_all_card_image_ids(attempts)
    existing_ids = get_existing_card_ids(images_save_location)
    new_ids = sorted(set(id_to_name.keys()) - existing_ids)

    print(f"Total cards in API: {len(id_to_name)}")
    print(f"Cards already downloaded: {len(existing_ids)}")
    print(f"New cards to download: {len(new_ids)}")

    if not new_ids:
        print("All cards are up to date. Nothing to download.")
        return (0, 0, [])

    new_cards = [(id, id_to_name[id]) for id in new_ids]
    return download_selected(images_save_location, attempts, new_cards, max_workers=max_workers)
