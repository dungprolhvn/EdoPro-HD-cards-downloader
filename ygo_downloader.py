import argparse
import time

from downloader import (
    DEFAULT_WORKERS,
    MAX_WORKERS,
    MIN_WORKERS,
    download_all,
    download_new,
    download_selected,
)


def _validate_workers(value):
    try:
        workers = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be an integer between {MIN_WORKERS} and {MAX_WORKERS}")
    if not (MIN_WORKERS <= workers <= MAX_WORKERS):
        raise argparse.ArgumentTypeError(f"must be between {MIN_WORKERS} and {MAX_WORKERS}")
    return workers


def main():
    parser = argparse.ArgumentParser(description="YGO Card Image Downloader")
    parser.add_argument('-f', '--target-folder', type=str, default=r"C:\ProjectIgnis\pics", help='Directory to save images')
    parser.add_argument('-a', '--download-attempts', type=int, default=3, help='Number of download attempts for each image in case of failure')
    parser.add_argument('-r', '--retry', type=int, default=3, help='Number of download retries (for images that are failed to download after all attempt)')
    parser.add_argument('-n', '--new-only', action='store_true', help='Only download new cards that are not already in the target folder')
    parser.add_argument(
        '-w', '--workers',
        type=_validate_workers,
        default=DEFAULT_WORKERS,
        help=f'Number of download worker threads ({MIN_WORKERS}-{MAX_WORKERS}, default: {DEFAULT_WORKERS} based on rate limit)',
    )
    args = parser.parse_args()

    IMAGES_SAVE_LOCATION = args.target_folder
    IMAGES_DOWNLOAD_ATTEMPTS = args.download_attempts
    RETRY = args.retry
    WORKERS = args.workers
    
    
    start = time.time()
    print("Download started!")
    if args.new_only:
        success, failure, failure_images_id = download_new(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS, max_workers=WORKERS)
    else:
        success, failure, failure_images_id = download_all(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS, max_workers=WORKERS)
    with open('result.txt', 'w', encoding='utf-8') as f:
        f.writelines(f"{id} {name}\n" for id, name in failure_images_id)
    end = time.time()
    total_time = (end - start) / 60
    print(f"Downloaded {success} images in {total_time} minutes.\nFailed to download {failure} images.\nFailure card images id are stored to result.txt")

    retry = 0
    while retry < RETRY and failure_images_id:
        print("-----------------------------------")
        print("Retrying to download failed images. Click Ctrl + C to stop")
        retry_start = time.time()
        success, failure, failure_images_id = download_selected(IMAGES_SAVE_LOCATION, IMAGES_DOWNLOAD_ATTEMPTS, failure_images_id, max_workers=WORKERS)
        with open('result.txt', 'w', encoding='utf-8') as f:
            f.writelines(f"{id} {name}\n" for id, name in failure_images_id)
        retry_time = (time.time() - retry_start) / 60
        print(f"RETRY #{retry + 1}:\nDownloaded {success} images in {retry_time} minutes.\nFailed to download {failure} images.\nFailure card images id are stored to result.txt")
        retry += 1

    
if __name__ == '__main__':
    main()


